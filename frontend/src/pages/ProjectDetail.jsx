import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../AuthContext.jsx';
import { api, fieldErrors } from '../api.js';
import TaskForm from '../components/TaskForm.jsx';
import {
  EmptyState, ErrorBanner, Field, Modal, Pagination, PRIORITY, PriorityBadge, Spinner, STATUS,
  fmtDate, useDebounced, useLoad, useToast,
} from '../components/ui.jsx';

function EditProjectModal({ project, onClose, onSaved }) {
  const toast = useToast();
  const [form, setForm] = useState({ name: project.name, description: project.description || '', status: project.status });
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) return setErrors({ name: 'Give the project a name' });
    setBusy(true);
    setApiError(null);
    try {
      await api.updateProject(project.id, { name: form.name.trim(), description: form.description.trim() || null, status: form.status });
      toast('Project updated');
      onSaved();
    } catch (err) {
      setErrors(fieldErrors(err));
      setApiError(err);
      setBusy(false);
    }
  };

  return (
    <Modal title="Edit project" onClose={onClose}>
      <form className="form" onSubmit={submit} noValidate>
        <ErrorBanner error={apiError} />
        <Field label="Name" error={errors.name}>
          <input value={form.name} maxLength={120} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </Field>
        <Field label="Description" error={errors.description}>
          <textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </Field>
        <Field label="Status">
          <select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
            <option value="active">Active</option>
            <option value="archived">Archived</option>
          </select>
        </Field>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</button>
      </form>
    </Modal>
  );
}

function Members({ project, isOwner, onChanged }) {
  const toast = useToast();
  const [email, setEmail] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const add = async (e) => {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email)) return setError({ message: 'Enter a valid email address' });
    setBusy(true);
    setError(null);
    try {
      await api.addMember(project.id, email);
      setEmail('');
      toast('Member added');
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const remove = async (m) => {
    if (!window.confirm(`Remove ${m.user.full_name} from this project? Their tasks will become unassigned.`)) return;
    try {
      await api.removeMember(project.id, m.user.id);
      toast('Member removed');
      onChanged();
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  return (
    <section className="panel">
      <div className="panel-head"><h2>Members</h2><span>{project.memberships.length}</span></div>
      <ul className="members">
        {project.memberships.map((m) => (
          <li key={m.user.id}>
            <div>
              <strong>{m.user.full_name}</strong>
              {m.user.id === project.owner_id && <span className="tag">Owner</span>}
              <div className="row-sub">{m.user.email}</div>
            </div>
            {isOwner && m.user.id !== project.owner_id && (
              <button className="btn btn-quiet" onClick={() => remove(m)}>Remove</button>
            )}
          </li>
        ))}
      </ul>
      {isOwner && (
        <form className="inline-form" onSubmit={add} noValidate>
          <input type="email" placeholder="Add by email" value={email} onChange={(e) => setEmail(e.target.value)} aria-label="Member email" />
          <button className="btn" disabled={busy}>{busy ? 'Adding…' : 'Add member'}</button>
        </form>
      )}
      <ErrorBanner error={error} />
    </section>
  );
}

function Tasks({ project }) {
  const toast = useToast();
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [priority, setPriority] = useState('');
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const debounced = useDebounced(search);

  const { data, loading, error, reload } = useLoad(
    () => api.listTasks(project.id, { search: debounced, status, priority, page, page_size: 8 }),
    [project.id, debounced, status, priority, page]
  );

  const changeStatus = async (task, next) => {
    try {
      await api.updateTask(task.id, { status: next });
      toast(`Moved to ${STATUS[next]}`);
    } catch (err) {
      toast(err.message, 'error'); // e.g. policy: completion needs an assignee + full info
    }
    reload();
  };

  const filtered = !!(debounced || status || priority);

  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Tasks</h2>
        <button className="btn btn-primary" onClick={() => setCreating(true)}>New task</button>
      </div>

      <div className="toolbar">
        <input type="search" placeholder="Search tasks" value={search} aria-label="Search tasks"
          onChange={(e) => { setSearch(e.target.value); setPage(1); }} />
        <select value={status} aria-label="Filter by status" onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {Object.entries(STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        <select value={priority} aria-label="Filter by priority" onChange={(e) => { setPriority(e.target.value); setPage(1); }}>
          <option value="">All priorities</option>
          {Object.entries(PRIORITY).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>

      {loading && <Spinner label="Loading tasks" />}
      <ErrorBanner error={error} onRetry={reload} />

      {!loading && !error && data.items.length === 0 && (
        <EmptyState title={filtered ? 'No tasks match' : 'No tasks yet'}
          action={!filtered && <button className="btn btn-primary" onClick={() => setCreating(true)}>Add the first task</button>}>
          {filtered ? 'Try clearing a filter or searching for something else.' : 'Break the work down into tasks and assign them to members.'}
        </EmptyState>
      )}

      {!loading && !error && data.items.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>Task</th><th>Priority</th><th>Status</th><th>Assignee</th><th>Due</th></tr>
            </thead>
            <tbody>
              {data.items.map((t) => (
                <tr key={t.id}>
                  <td><Link to={`/tasks/${t.id}`} className="task-link">{t.title}</Link></td>
                  <td><PriorityBadge priority={t.priority} /></td>
                  <td>
                    <select className={`status-select badge-${t.status}`} value={t.status} aria-label={`Status of ${t.title}`}
                      onChange={(e) => changeStatus(t, e.target.value)}>
                      {Object.entries(STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                    </select>
                  </td>
                  <td>{t.assignee ? t.assignee.full_name : <span className="muted">Unassigned</span>}</td>
                  <td>{fmtDate(t.due_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {data && <Pagination page={data.page} pages={data.pages} total={data.total} onChange={setPage} />}

      {creating && (
        <Modal title="New task" onClose={() => setCreating(false)}>
          <TaskForm
            members={project.memberships}
            submitLabel="Create task"
            onSubmit={async (payload) => {
              await api.createTask(project.id, payload);
              toast('Task created');
              setCreating(false);
              reload();
            }}
          />
        </Modal>
      )}
    </section>
  );
}

export default function ProjectDetail() {
  const { projectId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const { data: project, loading, error, reload } = useLoad(() => api.getProject(projectId), [projectId]);

  if (loading && !project) return <Spinner label="Loading project" />;
  if (error) {
    return (
      <>
        <ErrorBanner error={error} onRetry={error.status === 403 || error.status === 404 ? undefined : reload} />
        <Link to="/projects" className="btn">Back to projects</Link>
      </>
    );
  }

  const isOwner = project.owner_id === user.id;

  const remove = async () => {
    if (!window.confirm(`Delete "${project.name}" and all of its tasks? This cannot be undone.`)) return;
    try {
      await api.deleteProject(project.id);
      toast('Project deleted');
      navigate('/projects');
    } catch (err) {
      toast(err.message, 'error');
    }
  };

  return (
    <>
      <Link to="/projects" className="crumb">Projects</Link>
      <header className="page-head">
        <div>
          <h1>{project.name}</h1>
          <p className="lede">{project.description || 'No description yet.'}</p>
        </div>
        {isOwner && (
          <div className="actions">
            <button className="btn" onClick={() => setEditing(true)}>Edit project</button>
            <button className="btn btn-danger" onClick={remove}>Delete project</button>
          </div>
        )}
      </header>

      <div className="layout-2">
        <Tasks project={project} />
        <Members project={project} isOwner={isOwner} onChanged={reload} />
      </div>

      {editing && <EditProjectModal project={project} onClose={() => setEditing(false)} onSaved={() => { setEditing(false); reload(); }} />}
    </>
  );
}
