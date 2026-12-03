import { Link, useNavigate, useParams } from 'react-router-dom';
import { useAuth } from '../AuthContext.jsx';
import { api } from '../api.js';
import TaskForm from '../components/TaskForm.jsx';
import { ErrorBanner, PriorityBadge, Spinner, StatusBadge, fmtDate, useLoad, useToast } from '../components/ui.jsx';

export default function TaskDetail() {
  const { taskId } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const { data, loading, error, reload } = useLoad(async () => {
    const task = await api.getTask(taskId);
    const project = await api.getProject(task.project_id);
    return { task, project };
  }, [taskId]);

  if (loading && !data) return <Spinner label="Loading task" />;
  if (error) {
    return (
      <>
        <ErrorBanner error={error} onRetry={error.status === 403 || error.status === 404 ? undefined : reload} />
        <Link to="/projects" className="btn">Back to projects</Link>
      </>
    );
  }

  const { task, project } = data;
  const canEdit = task.creator_id === user.id || task.assignee_id === user.id;
  const isOwner = project.owner_id === user.id;

  const remove = async () => {
    if (!window.confirm('Delete this task? This cannot be undone.')) return;
    try {
      await api.deleteTask(task.id);
      toast('Task deleted');
      navigate(`/projects/${project.id}`);
    } catch (err) {
      toast(err.message, 'error'); // e.g. only Todo tasks can be deleted, by the project owner
    }
  };

  return (
    <>
      <Link to={`/projects/${project.id}`} className="crumb">{project.name}</Link>
      <header className="page-head">
        <div>
          <h1>{task.title}</h1>
          <div className="meta-line">
            <StatusBadge status={task.status} />
            <PriorityBadge priority={task.priority} />
          </div>
        </div>
        {isOwner && <button className="btn btn-danger" onClick={remove}>Delete task</button>}
      </header>

      <div className="layout-2">
        <section className="panel">
          <div className="panel-head"><h2>Details</h2></div>
          {!canEdit && (
            <div className="banner banner-info">Only the task's creator or assignee can edit it.</div>
          )}
          <TaskForm
            key={task.updated_at}
            initial={task}
            members={project.memberships}
            disabled={!canEdit}
            submitLabel="Save changes"
            onSubmit={async (payload) => {
              await api.updateTask(task.id, payload);
              toast('Task updated');
              reload();
            }}
          />
        </section>

        <aside className="panel">
          <div className="panel-head"><h2>Activity</h2></div>
          <dl className="facts facts-col">
            <div><dt>Created by</dt><dd>{task.creator.full_name}</dd></div>
            <div><dt>Assignee</dt><dd>{task.assignee ? task.assignee.full_name : 'Unassigned'}</dd></div>
            <div><dt>Due</dt><dd>{fmtDate(task.due_date)}</dd></div>
            <div><dt>Created</dt><dd>{fmtDate(task.created_at)}</dd></div>
            <div><dt>Last updated</dt><dd>{fmtDate(task.updated_at)}</dd></div>
            <div><dt>Completed</dt><dd>{fmtDate(task.completed_at)}</dd></div>
          </dl>
        </aside>
      </div>
    </>
  );
}
