import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, fieldErrors } from '../api.js';
import {
  EmptyState, ErrorBanner, Field, Modal, Pagination, Spinner, useDebounced, useLoad, useToast,
} from '../components/ui.jsx';

function NewProjectModal({ onClose }) {
  const navigate = useNavigate();
  const toast = useToast();
  const [form, setForm] = useState({ name: '', description: '' });
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) return setErrors({ name: 'Give the project a name' });
    setBusy(true);
    setApiError(null);
    try {
      const p = await api.createProject({ name: form.name.trim(), description: form.description.trim() || null });
      toast('Project created');
      navigate(`/projects/${p.id}`);
    } catch (err) {
      setErrors(fieldErrors(err));
      setApiError(err);
      setBusy(false);
    }
  };

  return (
    <Modal title="New project" onClose={onClose}>
      <form className="form" onSubmit={submit} noValidate>
        <ErrorBanner error={apiError} />
        <Field label="Name" error={errors.name}>
          <input value={form.name} maxLength={120} autoFocus onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label="Description" error={errors.description}>
          <textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create project'}</button>
      </form>
    </Modal>
  );
}

export default function Projects() {
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const debounced = useDebounced(search);

  const { data, loading, error, reload } = useLoad(
    () => api.listProjects({ search: debounced, status, page, page_size: 10 }),
    [debounced, status, page]
  );

  const filtered = !!(debounced || status);

  return (
    <>
      <header className="page-head">
        <h1>Projects</h1>
        <button className="btn btn-primary" onClick={() => setCreating(true)}>New project</button>
      </header>

      <div className="toolbar">
        <input
          type="search"
          placeholder="Search projects"
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1); }}
          aria-label="Search projects"
        />
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }} aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </select>
      </div>

      {loading && <Spinner label="Loading projects" />}
      <ErrorBanner error={error} onRetry={reload} />

      {!loading && !error && data.items.length === 0 && (
        <EmptyState
          title={filtered ? 'No projects match' : 'No projects yet'}
          action={!filtered && <button className="btn btn-primary" onClick={() => setCreating(true)}>Create a project</button>}
        >
          {filtered ? 'Try a different search or status.' : 'Create a project to start tracking tasks with your team.'}
        </EmptyState>
      )}

      {!loading && !error && data.items.length > 0 && (
        <ul className="rows">
          {data.items.map((p) => (
            <li key={p.id}>
              <Link to={`/projects/${p.id}`} className="row">
                <div>
                  <div className="row-title">{p.name}</div>
                  <div className="row-sub">{p.description || 'No description'}</div>
                </div>
                <div className="row-meta">
                  <span>{p.memberships.length} {p.memberships.length === 1 ? 'member' : 'members'}</span>
                  <span className={`badge badge-${p.status === 'active' ? 'in_progress' : 'todo'}`}>
                    {p.status === 'active' ? 'Active' : 'Archived'}
                  </span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />}
      {creating && <NewProjectModal onClose={() => setCreating(false)} />}
    </>
  );
}
