from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from datetime import date
from typing import List
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..database import get_db
from ..deps import require_role
from ..models import Application, EmployerProfile, Job, JobSeekerProfile, User, UserRole
from ..schemas import (
    CandidateOut,
    EmployerProfileOut,
    EmployerProfileUpdate,
    JobCreate,
    JobOut,
    JobStatusUpdate,
    CandidateEmailSend,
    ApplicationOut,
)
from ..services.ai import ai_service
from ..services.embeddings import embedder, job_embedding_text
from ..services.email import send_candidate_outreach_email
from ..services.matching import compute_match
from ..services.skills import merge_skills, normalize_skills

router = APIRouter(prefix="/employer", tags=["Employer"])
employer_only = require_role(UserRole.EMPLOYER)


def _profile(user: User) -> EmployerProfile:
    if user.employer_profile is None:
        raise HTTPException(status_code=400, detail="Employer profile is missing")
    return user.employer_profile


def _own_job(db: Session, employer_id: int, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.employer_id != employer_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def _job_payload(job: Job) -> JobOut:
    payload = JobOut.model_validate(job).model_dump()
    payload["application_count"] = len(job.applications)
    return JobOut(**payload)


@router.get("/profile", response_model=EmployerProfileOut)
def get_profile(user: User = Depends(employer_only)) -> EmployerProfile:
    return _profile(user)


@router.put("/profile", response_model=EmployerProfileOut)
def update_profile(
    payload: EmployerProfileUpdate,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> EmployerProfile:
    profile = _profile(user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        if isinstance(value, str):
            value = value.strip() or None
        setattr(profile, field, value)
    if not profile.company_name:
        raise HTTPException(status_code=400, detail="Company name is required")
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> JobOut:
    profile = _profile(user)
    extracted = ai_service.extract_job_skills(payload.title, payload.description)
    skills = normalize_skills(merge_skills(payload.required_skills, extracted))
    embedding = embedder.embed(
        job_embedding_text(payload.title, payload.description, skills, payload.location)
    )

    job = Job(
        employer_id=profile.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        qualifications=payload.qualifications.strip(),
        required_skills=skills,
        location=payload.location,
        job_type=payload.job_type,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        currency=payload.currency,
        deadline=payload.deadline,
        status="open",
        embedding=embedding,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _job_payload(job)


@router.get("/jobs", response_model=list[JobOut])
def my_jobs(
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> list[JobOut]:
    profile = _profile(user)
    jobs = db.scalars(
        select(Job)
        .options(selectinload(Job.employer), selectinload(Job.applications))
        .where(Job.employer_id == profile.id)
        .order_by(Job.created_at.desc())
    ).all()
    return [_job_payload(job) for job in jobs]


@router.patch("/jobs/{job_id}", response_model=JobOut)
def update_job(
    job_id: int,
    payload: JobStatusUpdate,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> JobOut:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)
    updates = payload.model_dump(exclude_unset=True)

    if "title" in updates:
        job.title = updates["title"].strip()
    if "description" in updates:
        job.description = updates["description"].strip()
    if "required_skills" in updates:
        job.required_skills = normalize_skills(updates["required_skills"])
    if "location" in updates:
        job.location = updates["location"].strip() if updates["location"] else None
    if "job_type" in updates:
        job.job_type = updates["job_type"]
    if "salary_min" in updates:
        job.salary_min = updates["salary_min"]
    if "salary_max" in updates:
        job.salary_max = updates["salary_max"]
    if "currency" in updates:
        job.currency = updates["currency"].strip().upper() or "USD"
    if "deadline" in updates:
        if updates["deadline"] is not None and updates["deadline"] < date.today():
            raise HTTPException(status_code=400, detail="Deadline cannot be in the past")
        job.deadline = updates["deadline"]
    if "status" in updates:
        job.status = updates["status"]

    salary_min = job.salary_min
    salary_max = job.salary_max
    if salary_min is not None and salary_max is not None and salary_min > salary_max:
        raise HTTPException(status_code=400, detail="salary_min cannot be greater than salary_max")

    job.embedding = embedder.embed(
        job_embedding_text(job.title, job.description, job.required_skills, job.location)
    )
    db.commit()
    db.refresh(job)
    return _job_payload(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> Response:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/jobs/{job_id}/candidates", response_model=list[CandidateOut])
def job_candidates(
    job_id: int,
    candidate_status: str = Query(
        default="all", alias="status", pattern="^(all|applied|eligible)$"
    ),
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> list[CandidateOut]:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)
    applications = db.scalars(select(Application).where(Application.job_id == job.id)).all()
    applied_by_seeker = {application.seeker_id: application for application in applications}
    minimum = settings.min_apply_match_score

    seekers = db.scalars(
        select(JobSeekerProfile).options(
            selectinload(JobSeekerProfile.user), selectinload(JobSeekerProfile.cvs)
        )
    ).all()

    candidates: list[dict] = []
    for seeker in seekers:
        if seeker.user is None or not seeker.user.is_active:
            continue
        active = [cv for cv in seeker.cvs if cv.is_active]
        if not active:
            continue
        cv = max(active, key=lambda item: item.id)
        skills = merge_skills(cv.skills, seeker.manual_skills)
        match = compute_match(cv.embedding or [], job.embedding or [], skills, job.required_skills)
        applied = seeker.id in applied_by_seeker
        eligible = match["score"] >= minimum
        if candidate_status == "applied" and not applied:
            continue
        if candidate_status == "eligible" and not eligible:
            continue
        if candidate_status == "all" and not (applied or eligible):
            continue
        candidates.append(
            {
                "seeker": seeker,
                "cv": cv,
                "skills": skills,
                "match": match,
                "applied": applied,
                "eligible": eligible,
            }
        )

    candidates.sort(key=lambda item: item["match"]["score"], reverse=True)
    results: list[CandidateOut] = []
    for index, candidate in enumerate(candidates[:30]):
        seeker: JobSeekerProfile = candidate["seeker"]
        match = candidate["match"]
        if index < 5:
            explanation = ai_service.explain_match(
                job.title,
                match["score"],
                match["matched_skills"],
                match["missing_skills"],
                cv.job_titles if (cv := candidate["cv"]) else [],
                candidate["skills"],
            )
        else:
            explanation = ai_service.quick_explanation(
                job.title, match["score"], match["matched_skills"], match["missing_skills"]
            )
        application = applied_by_seeker.get(seeker.id)
        results.append(
            CandidateOut(
                seeker_id=seeker.id,
                full_name=seeker.user.full_name,
                email=seeker.user.email,
                headline=seeker.headline,
                location=seeker.location,
                skills=candidate["skills"],
                score=match["score"],
                semantic_score=match["semantic_score"],
                skill_score=match["skill_score"],
                matched_skills=match["matched_skills"],
                missing_skills=match["missing_skills"],
                explanation=explanation,
                applied=candidate["applied"],
                eligible=candidate["eligible"],
                application_id=application.id if application else None,
                cv_filename=candidate["cv"].filename,
            )
        )

    return results


@router.post("/jobs/{job_id}/candidates/send-emails")
def send_candidate_emails(
    job_id: int,
    payload: CandidateEmailSend,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)

    applications = db.scalars(select(Application).where(Application.job_id == job.id)).all()
    applied_by_seeker = {application.seeker_id: application for application in applications}

    seekers = db.scalars(
        select(JobSeekerProfile).options(
            selectinload(JobSeekerProfile.user), selectinload(JobSeekerProfile.cvs)
        )
    ).all()

    minimum = settings.min_apply_match_score

    sent: list[dict] = []
    failed: list[dict] = []

    for seeker in seekers:
        if seeker.user is None or not seeker.user.is_active:
            continue
        if seeker.id not in payload.candidate_ids:
            continue
        if seeker.id in applied_by_seeker:
            failed.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "reason": "already_applied"}
            )
            continue
        active = [cv for cv in seeker.cvs if cv.is_active]
        if not active:
            continue
        cv = max(active, key=lambda item: item.id)
        skills = merge_skills(cv.skills, seeker.manual_skills)
        match = compute_match(cv.embedding or [], job.embedding or [], skills, job.required_skills)
        eligible = match["score"] >= minimum

        if not eligible:
            failed.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "reason": "not_eligible"}
            )
            continue

        apply_url = f"{settings.frontend_url.rstrip('/')}/jobs"

        try:
            send_candidate_outreach_email(
                to_email=seeker.user.email,
                full_name=seeker.user.full_name,
                job_title=job.title,
                apply_url=apply_url,
            )
            sent.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "job_title": job.title}
            )
        except RuntimeError as e:
            failed.append({"candidate_id": seeker.id, "email": seeker.user.email, "reason": str(e)})

    return {
        "sent": sent,
        "failed": failed,
    }


@router.get("/jobs/{job_id}/candidates/qualified", response_model=List[CandidateOut])
def job_qualified_candidates(
    job_id: int,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> list[CandidateOut]:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)
    minimum = settings.min_qualify_match_score

    # Check for existing invitations (separate from Applications)
    existing_invitations = {
        inv.seeker_id: inv for inv in
        db.scalars(select(Invitation).where(Invitation.job_id == job.id)).all()
    }

    seekers = db.scalars(
        select(JobSeekerProfile).options(
            selectinload(JobSeekerProfile.user), selectinload(JobSeekerProfile.cvs)
        )
    ).all()

    candidates: list[dict] = []
    for seeker in seekers:
        if seeker.user is None or not seeker.user.is_active:
            continue
        active = [cv for cv in seeker.cvs if cv.is_active]
        if not active:
            continue
        cv = max(active, key=lambda item: item.id)
        skills = merge_skills(cv.skills, seeker.manual_skills)
        match = compute_match(cv.embedding or [], job.embedding or [], skills, job.required_skills)
        applied = seeker.id in {a.seeker_id for a in applications}
        eligible = match["score"] >= minimum
        # Skip if already invited (via Invitation model, not Application)
        if seeker.id in existing_invitations and existing_invitations[seeker.id].status == "sent":
            continue
        candidates.append(
            {
                "seeker": seeker,
                "cv": cv,
                "skills": skills,
                "match": match,
                "applied": applied,
                "eligible": eligible,
            }
        )

    candidates.sort(key=lambda item: item["match"]["score"], reverse=True)
    results: list[CandidateOut] = []
    for index, candidate in enumerate(candidates[:30]):
        seeker: JobSeekerProfile = candidate["seeker"]
        match = candidate["match"]
        if index < 5:
            explanation = ai_service.explain_match(
                job.title,
                match["score"],
                match["matched_skills"],
                match["missing_skills"],
                cv.job_titles if (cv := candidate["cv"]) else [],
                candidate["skills"],
            )
        else:
            explanation = ai_service.quick_explanation(
                job.title, match["score"], match["matched_skills"], match["missing_skills"]
            )
        application = None
        results.append(
            CandidateOut(
                seeker_id=seeker.id,
                full_name=seeker.user.full_name,
                email=seeker.user.email,
                headline=seeker.headline,
                location=seeker.location,
                skills=candidate["skills"],
                score=match["score"],
                semantic_score=match["semantic_score"],
                skill_score=match["skill_score"],
                matched_skills=match["matched_skills"],
                missing_skills=match["missing_skills"],
                explanation=explanation,
                applied=applied,
                eligible=candidate["eligible"],
                application_id=application.id if application else None,
                cv_filename=candidate["cv"].filename,
            )
        )
    return results


@router.post("/jobs/{job_id}/candidates/invite", response_model=dict)
def invite_candidates(
    payload: CandidateEmailSend,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)

    # Check job is open
    if job.status != "open":
        return {"sent": [], "failed": [{"reason": "job_closed"}]}

    # Check existing invitations and applications
    existing_invitations = {
        inv.seeker_id: inv for inv in
        db.scalars(select(Invitation).where(Invitation.job_id == job.id)).all()
    }
    applications = db.scalars(select(Application).where(Application.job_id == job.id)).all()
    applied_by_seeker = {application.seeker_id: application for application in applications}

    send_payload = CandidateEmailSend(
        candidate_ids=payload.candidate_ids,
        # message will be included in email
    )

    # Rate limiting: check for already invited or applied
    sent: list[dict] = []
    failed: list[dict] = []

    seekers = db.scalars(
        select(JobSeekerProfile).options(
            selectinload(JobSeekerProfile.user), selectinload(JobSeekerProfile.cvs)
        )
    ).all()

    for seeker in seekers:
        if seeker.user is None or not seeker.user.is_active:
            continue
        if seeker.id not in send_payload.candidate_ids:
            continue
        # Skip if already applied
        if seeker.id in applied_by_seeker:
            failed.append(
                {"candidate_id": seeker.id, "reason": "already_applied"}
            )
            continue
        # Skip if already invited (via Invitation model)
        if seeker.id in existing_invitations and existing_invitations[seeker.id].status in ("sent", "invited"):
            failed.append(
                {"candidate_id": seeker.id, "reason": "already_invited"}
            )
            continue

        active = [cv for cv in seeker.cvs if cv.is_active]
        if not active:
            failed.append({"candidate_id": seeker.id, "reason": "no_active_cv"})
            continue

        cv = max(active, key=lambda item: item.id)
        skills = merge_skills(cv.skills, seeker.manual_skills)
        match = compute_match(cv.embedding or [], job.embedding or [], skills, job.required_skills)
        eligible = match["score"] >= settings.min_qualify_match_score

        if not eligible:
            failed.append(
                {"candidate_id": seeker.id, "reason": "not_eligible", "score": match["score"]}
            )
            continue

        # Create Invitation record (never creates Application)
        invitation = Invitation(
            job_id=job.id,
            seeker_id=seeker.id,
            status="sent",
            message=payload.message,
        )
        db.add(invitation)

        apply_url = f"{settings.frontend_url.rstrip('/')}/jobs"

        try:
            send_candidate_outreach_email(
                to_email=seeker.user.email,
                full_name=seeker.user.full_name,
                job_title=job.title,
                apply_url=apply_url,
                message=payload.message,  # Pass message if function supports it
            )
            # Update invitation status
            invitation.status = "sent"
            db.commit()

            sent.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "job_title": job.title}
            )
        except RuntimeError as e:
            invitation.status = "failed"
            db.commit()
            failed.append({"candidate_id": seeker.id, "email": seeker.user.email, "reason": str(e)})

    return {
        "sent": sent,
        "failed": failed,
    }


@router.post("/jobs/{job_id}/candidates/send-emails")
def send_candidate_emails(
    job_id: int,
    payload: CandidateEmailSend,
    user: User = Depends(employer_only),
    db: Session = Depends(get_db),
) -> dict:
    profile = _profile(user)
    job = _own_job(db, profile.id, job_id)

    applications = db.scalars(select(Application).where(Application.job_id == job.id)).all()
    applied_by_seeker = {application.seeker_id: application for application in applications}

    seekers = db.scalars(
        select(JobSeekerProfile).options(
            selectinload(JobSeekerProfile.user), selectinload(JobSeekerProfile.cvs)
        )
    ).all()

    minimum = settings.min_apply_match_score

    sent: list[dict] = []
    failed: list[dict] = []

    for seeker in seekers:
        if seeker.user is None or not seeker.user.is_active:
            continue
        if seeker.id not in payload.candidate_ids:
            continue
        if seeker.id in applied_by_seeker:
            failed.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "reason": "already_applied"}
            )
            continue
        active = [cv for cv in seeker.cvs if cv.is_active]
        if not active:
            continue
        cv = max(active, key=lambda item: item.id)
        skills = merge_skills(cv.skills, seeker.manual_skills)
        match = compute_match(cv.embedding or [], job.embedding or [], skills, job.required_skills)
        eligible = match["score"] >= minimum

        if not eligible:
            failed.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "reason": "not_eligible"}
            )
            continue

        apply_url = f"{settings.frontend_url.rstrip('/')}/jobs"

        try:
            send_candidate_outreach_email(
                to_email=seeker.user.email,
                full_name=seeker.user.full_name,
                job_title=job.title,
                apply_url=apply_url,
            )
            sent.append(
                {"candidate_id": seeker.id, "email": seeker.user.email, "job_title": job.title}
            )
        except RuntimeError as e:
            failed.append({"candidate_id": seeker.id, "email": seeker.user.email, "reason": str(e)})

    return {
        "sent": sent,
"failed": failed,
}