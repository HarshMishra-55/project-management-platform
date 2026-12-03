import { Link } from 'react-router-dom';
import { useAuth } from '../AuthContext.jsx';
import { api } from '../api.js';
import { EmptyState, ErrorBanner, Spinner, useLoad } from '../components/ui.jsx';

export default function Dashboard() {
  const { user } = useAuth();
  const { data: s, loading, error, reload } = useLoad(() => api.stats(), []);

  if (loading) return <Spinner label="Loading your dashboard" />;
  if (error) return <ErrorBanner error={error} onRetry={reload} />;

  const pct = s.total_tasks ? Math.round((s.completed_tasks / s.total_tasks) * 100) : 0;
  const items = [
    ['Total projects', s.total_projects],
    ['Active projects', s.active_projects],
    ['Total tasks', s.total_tasks],
    ['Completed tasks', s.completed_tasks],
    ['Pending tasks', s.pending_tasks],
  ];

  return (
    <>
      <header className="page-head">
        <h1>Welcome back, {user.full_name.split(' ')[0]}</h1>
      </header>

      {s.total_projects === 0 ? (
        <EmptyState
          title="No projects yet"
          action={<Link className="btn btn-primary" to="/projects">Create your first project</Link>}
        >
          Projects hold your tasks and team. Start one to see your numbers here.
        </EmptyState>
      ) : (
        <>
          <section className="stat-strip" aria-label="Overview">
            {items.map(([label, value]) => (
              <div key={label} className="stat">
                <div className="stat-value">{value}</div>
                <div className="stat-label">{label}</div>
              </div>
            ))}
          </section>

          <section className="panel">
            <div className="panel-head">
              <h2>Overall progress</h2>
              <span>{pct}% of tasks completed</span>
            </div>
            <div className="progress" role="progressbar" aria-valuenow={pct} aria-valuemin="0" aria-valuemax="100">
              <div className="progress-bar" style={{ width: `${pct}%` }} />
            </div>
            <dl className="facts">
              <div><dt>To do</dt><dd>{s.todo_tasks}</dd></div>
              <div><dt>In progress</dt><dd>{s.in_progress_tasks}</dd></div>
              <div><dt>Overdue</dt><dd className={s.overdue_tasks ? 'danger' : ''}>{s.overdue_tasks}</dd></div>
              <div><dt>Assigned to you</dt><dd>{s.assigned_to_me}</dd></div>
            </dl>
          </section>
        </>
      )}
    </>
  );
}
