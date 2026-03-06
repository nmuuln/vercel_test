<script lang="ts">
	import { onMount } from 'svelte';

	interface Project {
		id: string;
		name: string;
		topic: string;
		research_type: string;
		language: string;
		domain?: string;
		session_count?: number;
		latest_session_id?: string;
		updated_at: string;
	}

	let projects: Project[] = [];
	let loading = true;
	let error = '';

	onMount(async () => {
		await loadProjects();
	});

	async function loadProjects() {
		try {
			loading = true;
			error = '';
			const response = await fetch('/api/projects');
			if (!response.ok) {
				throw new Error('Failed to load projects');
			}
			const data = await response.json();
			projects = data.projects || [];
		} catch (e) {
			error = 'Failed to load projects';
			console.error(e);
		} finally {
			loading = false;
		}
	}

	function formatDate(dateString: string) {
		const date = new Date(dateString + (dateString.endsWith('Z') ? '' : 'Z'));
		return date.toLocaleString('en-US', {
			year: 'numeric',
			month: 'short',
			day: '2-digit',
			hour: '2-digit',
			minute: '2-digit'
		});
	}
</script>

<svelte:head>
	<title>Projects - UFE Research Writer</title>
</svelte:head>

<div class="container projects-page">
	<div class="header-row">
		<div>
			<h1>Projects</h1>
			<p>Organize work into projects with many sessions and a shared system prompt.</p>
		</div>
		<a href="/new" class="btn btn-primary">+ New Project</a>
	</div>

	{#if loading}
		<div class="state-box">Loading projects...</div>
	{:else if error}
		<div class="state-box error">
			<p>{error}</p>
			<button class="btn btn-secondary" on:click={loadProjects}>Retry</button>
		</div>
	{:else if projects.length === 0}
		<div class="state-box">
			<h2>No projects yet</h2>
			<p>Create your first project to start a multi-session workspace.</p>
			<a href="/new" class="btn btn-primary">Create Project</a>
		</div>
	{:else}
		<div class="project-grid">
			{#each projects as project}
				<a
					href={project.latest_session_id ? `/sessions/${project.latest_session_id}` : '/new'}
					class="project-card"
				>
					<div class="project-card-header">
						<h3>{project.name}</h3>
						<span class="chip">{project.language.toUpperCase()}</span>
					</div>
					<p class="topic">{project.topic}</p>
					<div class="meta-line">
						<span>{project.research_type}</span>
						<span>{project.domain || 'general'}</span>
						<span>{project.session_count || 0} sessions</span>
					</div>
					<div class="updated-at">Updated {formatDate(project.updated_at)}</div>
				</a>
			{/each}
		</div>
	{/if}
</div>

<style>
	.projects-page {
		display: flex;
		flex-direction: column;
		gap: 1.25rem;
	}

	.header-row {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		gap: 1rem;
	}

	.header-row p {
		color: var(--color-text-secondary);
		margin-top: 0.25rem;
	}

	.state-box {
		border: 1px solid var(--color-border);
		border-radius: 12px;
		padding: 2rem;
		background: white;
		text-align: center;
	}

	.state-box.error {
		border-color: var(--color-error);
	}

	.project-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
		gap: 1rem;
	}

	.project-card {
		text-decoration: none;
		color: inherit;
		background: white;
		border: 1px solid var(--color-border);
		border-radius: 12px;
		padding: 1rem;
		display: flex;
		flex-direction: column;
		gap: 0.75rem;
		transition: border-color 0.2s, transform 0.2s, box-shadow 0.2s;
	}

	.project-card:hover {
		border-color: var(--color-primary);
		transform: translateY(-1px);
		box-shadow: 0 8px 16px rgba(15, 23, 42, 0.06);
	}

	.project-card-header {
		display: flex;
		justify-content: space-between;
		gap: 0.75rem;
	}

	.project-card-header h3 {
		font-size: 1.05rem;
	}

	.topic {
		color: var(--color-text-secondary);
		line-height: 1.5;
	}

	.chip {
		padding: 0.2rem 0.45rem;
		background: var(--color-primary);
		color: white;
		border-radius: 999px;
		font-size: 0.72rem;
		font-weight: 600;
	}

	.meta-line {
		display: flex;
		gap: 0.6rem;
		flex-wrap: wrap;
		font-size: 0.82rem;
		color: var(--color-text-secondary);
	}

	.updated-at {
		font-size: 0.76rem;
		color: var(--color-text-secondary);
		padding-top: 0.45rem;
		border-top: 1px solid var(--color-border);
	}
</style>
