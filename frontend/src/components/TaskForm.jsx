import { useState } from 'react';
import { fieldErrors } from '../api.js';
import { ErrorBanner, Field, PRIORITY, STATUS } from './ui.jsx';

/**
 * Shared create/edit form. `onSubmit(payload)` must return a promise;
 * server-side errors (validation or policy denials) are shown inline.
 */
export default function TaskForm({ initial = {}, members, onSubmit, submitLabel, disabled = false }) {
  const [form, setForm] = useState({
    title: initial.title || '',
    description: initial.description || '',
    priority: initial.priority || 'medium',
    status: initial.status || 'todo',
    due_date: initial.due_date || '',
    assignee_id: initial.assignee_id ?? '',
  });
  const [errors, setErrors] = useState({});
  const [apiError, setApiError] = useState(null);
  const [busy, setBusy] = useState(false);

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (ev) => {
    ev.preventDefault();
    setApiError(null);
    if (!form.title.trim()) {
      setErrors({ title: 'Give the task a title' });
      return;
    }
    setErrors({});
    setBusy(true);
    try {
      await onSubmit({
        title: form.title.trim(),
        description: form.description.trim() || null,
        priority: form.priority,
        status: form.status,
        due_date: form.due_date || null,
        assignee_id: form.assignee_id === '' ? null : Number(form.assignee_id),
      });
    } catch (err) {
      setErrors(fieldErrors(err));
      setApiError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="form" noValidate>
      <ErrorBanner error={apiError} />
      <Field label="Title" error={errors.title}>
        <input value={form.title} onChange={set('title')} maxLength={200} disabled={disabled} autoFocus />
      </Field>
      <Field label="Description" error={errors.description}>
        <textarea rows={4} value={form.description} onChange={set('description')} disabled={disabled} />
      </Field>
      <div className="grid-2">
        <Field label="Priority">
          <select value={form.priority} onChange={set('priority')} disabled={disabled}>
            {Object.entries(PRIORITY).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Status">
          <select value={form.status} onChange={set('status')} disabled={disabled}>
            {Object.entries(STATUS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </Field>
        <Field label="Due date" error={errors.due_date}>
          <input type="date" value={form.due_date} onChange={set('due_date')} disabled={disabled} />
        </Field>
        <Field label="Assignee">
          <select value={form.assignee_id} onChange={set('assignee_id')} disabled={disabled}>
            <option value="">Unassigned</option>
            {members.map((m) => <option key={m.user.id} value={m.user.id}>{m.user.full_name}</option>)}
          </select>
        </Field>
      </div>
      <button className="btn btn-primary" disabled={busy || disabled}>
        {busy ? 'Saving…' : submitLabel}
      </button>
    </form>
  );
}
