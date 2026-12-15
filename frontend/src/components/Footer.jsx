import { Link } from "react-router-dom";

export default function Footer() {
  return (
    <footer className="border-t border-white/10 bg-[#082f49] text-slate-300">
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-10 sm:px-6 lg:flex-row lg:items-start lg:justify-between lg:px-8">
        <div className="max-w-sm">
          <div className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-white/20 to-white/5 text-sm font-bold text-white ring-1 ring-inset ring-white/15">
              K
            </span>
            <span className="font-bold text-white">KLab</span>
          </div>
        </div>
        <div className="grid grid-cols-2 gap-8 text-sm sm:grid-cols-3">
          <div>
            <p className="font-semibold text-white">Employers</p>
            <ul className="mt-2 space-y-1.5 text-slate-300">
              <li><Link className="hover:text-white" to="/register?role=employer">Create account</Link></li>
              <li><Link className="hover:text-white" to="/login">Login</Link></li>
              <li><Link className="hover:text-white" to="/employer?tab=post">Add Jobs</Link></li>
            </ul>
          </div>
          <div>
            <p className="font-semibold text-white">Job seekers</p>
            <ul className="mt-2 space-y-1.5 text-slate-300">
              <li><Link className="hover:text-white" to="/jobs">Browse jobs</Link></li>
              <li><Link className="hover:text-white" to="/register">Create account</Link></li>
              <li><Link className="hover:text-white" to="/login">Login</Link></li>
            </ul>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <p className="font-semibold text-white">Scope</p>
            <p className="mt-2 text-xs leading-relaxed text-slate-300/80">
              TalentMatch supports recruitment decisions. It does not hire automatically, guarantee
              jobs, or issue certificates. Employers make the final decision.
            </p>
            <p className="mt-3 text-xs font-semibold text-white">Contact</p>
            <a
              className="mt-1 inline-block text-xs text-slate-300 hover:text-white"
              href="mailto:info@klabrwanda.rw"
            >
              info@klabrwanda.rw
            </a>
          </div>
        </div>
      </div>
      <div className="border-t border-white/10 py-4 text-center text-xs text-slate-400">
        © {new Date().getFullYear()} KLab. Demo project.
      </div>
    </footer>
  );
}
