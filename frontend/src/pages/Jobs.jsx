import { BriefcaseBusiness, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import EmptyState from "../components/EmptyState";
import Footer from "../components/Footer";
import { PageLoader } from "../components/Loader";
import Navbar from "../components/Navbar";
import PublicJobCard from "../components/PublicJobCard";
import { api } from "../lib/api";
import { jobTypeLabel } from "../lib/utils";

const JOB_TYPES = ["all", "full_time", "part_time", "contract", "internship", "remote"];

export default function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [jobType, setJobType] = useState("all");
  const [selectedJob, setSelectedJob] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const data = await api.get("/jobs?limit=100");
        if (!cancelled) setJobs(data);
      } catch (err) {
        if (!cancelled) setError(err.message);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return jobs.filter((job) => {
      const matchesType = jobType === "all" || job.job_type === jobType;
      const haystack = `${job.title} ${job.description} ${job.location || ""} ${job.employer?.company_name || ""} ${(job.required_skills || []).join(" ")}`.toLowerCase();
      return matchesType && (!needle || haystack.includes(needle));
    });
  }, [jobs, query, jobType]);

  return (
    <div className="flex min-h-screen flex-col bg-neutral-50">
      <Navbar />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-12 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <h1 className="text-3xl font-bold tracking-tight text-neutral-900">
            Explore open roles
          </h1>
          {!selectedJob ? (
            <p className="mt-2 text-sm leading-relaxed text-neutral-600">
              Browse every open position and the skills employers ask for. Create a free job seeker
              account to upload your CV, see your match score and apply.
            </p>
          ) : null}
        </div>

        {selectedJob ? (
          <div className="mt-8">
            <PublicJobCard
              key={selectedJob.id}
              job={selectedJob}
              detailView
              onBack={() => setSelectedJob(null)}
            />
          </div>
        ) : (
          <>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
              <div className="relative flex-1">
                <Search size={17} className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-neutral-400" />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search roles, skills, companies or locations…"
                  className="input pl-10"
                  aria-label="Search jobs"
                />
              </div>
              <select
                value={jobType}
                onChange={(event) => setJobType(event.target.value)}
                className="input sm:w-48"
                aria-label="Filter by job type"
              >
                {JOB_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type === "all" ? "All job types" : jobTypeLabel(type)}
                  </option>
                ))}
              </select>
            </div>

            {error ? <Alert className="mt-6" variant="error">{error}</Alert> : null}

            {loading ? (
              <PageLoader label="Loading open roles…" />
            ) : filtered.length ? (
              <>
                <p className="mt-6 text-sm text-neutral-500">
                  {filtered.length} open role{filtered.length === 1 ? "" : "s"}
                </p>
                <div className="mt-4 space-y-3">
                  {filtered.map((job) => (
                    <PublicJobCard key={job.id} job={job} onViewDetails={setSelectedJob} />
                  ))}
                </div>
              </>
            ) : (
              <div className="mt-8">
                <EmptyState
                  icon={BriefcaseBusiness}
                  title="No open roles match your filters"
                  description="Try a different skill, company or job type."
                  action={
                    <div className="flex flex-wrap justify-center gap-3">
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => {
                          setQuery("");
                          setJobType("all");
                        }}
                      >
                        Clear filters
                      </button>
                      <Link to="/register?role=employer" className="btn-secondary">
                        Hiring? Post a job
                      </Link>
                    </div>
                  }
                />
              </div>
            )}
          </>
        )}
      </main>
      <Footer />
    </div>
  );
}
