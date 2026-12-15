import { Building2, CalendarDays, Clock3, MapPin, Wallet } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { formatDate, formatSalary, jobTypeLabel } from "../lib/utils";
import { SkillList } from "./SkillTag";

export default function PublicJobCard({ job, onViewDetails, detailView = false, onBack }) {
  const { user } = useAuth();
  const canApply = !user || user.role === "job_seeker";
  const applyPath = user ? "/seeker?tab=jobs" : "/register?role=job_seeker";

  return (
    <div>
      {detailView ? (
        <button type="button" onClick={onBack} className="btn-secondary mb-4">
          Back to jobs
        </button>
      ) : null}
      <article className="rounded-xl border border-neutral-200 bg-neutral-50 p-4 shadow-sm sm:p-5">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 className="text-base font-semibold leading-snug">
              {detailView ? job.title : (
                <button
                  type="button"
                  onClick={() => onViewDetails?.(job)}
                  className="text-black underline decoration-black underline-offset-2 hover:text-neutral-700 focus:outline-none focus:ring-2 focus:ring-black"
                >
                  {job.title}
                </button>
              )}
            </h2>
            <p className="mt-1 flex items-center gap-1.5 text-sm font-medium text-neutral-800">
              <Building2 size={14} className="shrink-0 text-neutral-500" />
              {job.employer?.company_name || "Employer"}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-neutral-600">
              <span>{jobTypeLabel(job.job_type)}</span>
              {job.location ? (
                <span className="inline-flex items-center gap-1">
                  <MapPin size={12} /> {job.location}
                </span>
              ) : null}
              <span className="rounded-full border border-neutral-300 px-2 py-0.5 text-[11px] font-medium">
                Open
              </span>
            </div>
          </div>

          {canApply ? (
            detailView ? (
              <Link
                to={applyPath}
                className="shrink-0 rounded-md bg-black px-3 py-1.5 text-xs font-bold uppercase text-white shadow-sm transition hover:bg-neutral-800 focus:outline-none focus:ring-2 focus:ring-black focus:ring-offset-2"
              >
                Apply
              </Link>
            ) : (
              <button
                type="button"
                onClick={() => onViewDetails?.(job)}
                className="shrink-0 rounded-md bg-black px-3 py-1.5 text-xs font-bold uppercase text-white shadow-sm transition hover:bg-neutral-800 focus:outline-none focus:ring-2 focus:ring-black focus:ring-offset-2"
              >
                Apply
              </button>
            )
          ) : null}
        </div>

        <div className="mt-3 flex flex-wrap items-end justify-between gap-4 border-t border-neutral-200 pt-3">
          <div className="flex flex-wrap gap-x-5 gap-y-2 text-xs">
            {job.created_at ? (
              <div>
                <p className="flex items-center gap-1 text-black">
                  <CalendarDays size={12} /> Posted on
                </p>
                <p className="mt-1 text-neutral-700">{formatDate(job.created_at)}</p>
              </div>
            ) : null}
            <div>
              <p className="flex items-center gap-1 text-black">
                <Clock3 size={12} /> Deadline
              </p>
              <p className="mt-1 text-neutral-700">
                {job.deadline ? formatDate(job.deadline) : "Open until closed"}
              </p>
            </div>
            <div>
              <p className="flex items-center gap-1 text-black">
                <Wallet size={12} /> Salary
              </p>
              <p className="mt-1 text-neutral-700">{formatSalary(job)}</p>
            </div>
          </div>
        </div>
        {detailView ? (
          <div className="mt-5 space-y-5 border-t border-neutral-200 pt-4">
            <section>
              <h3 className="text-sm font-semibold text-neutral-900">Job description</h3>
              <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-neutral-700">
                {job.description}
              </p>
            </section>
            <section>
              <h3 className="mb-2 text-sm font-semibold text-neutral-900">Required skills</h3>
              <SkillList skills={job.required_skills} variant="course" empty="No specific skills listed." />
            </section>
          </div>
        ) : null}
      </article>
    </div>
  );
}
