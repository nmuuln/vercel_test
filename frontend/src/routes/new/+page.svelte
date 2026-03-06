<script lang="ts">
	import { goto } from '$app/navigation';

	type ToolKey = 'web_browsing' | 'pdf_reader' | 'code_execution' | 'internal_docs';

	let name = '';
	let researchType = 'literature_review';
	let topic = '';
	let language = 'en';
	let domain = '';
	let contextLimitValue = 80;
	let creating = false;
	let error = '';

	let toolsAllowed: Record<ToolKey, boolean> = {
		web_browsing: true,
		pdf_reader: true,
		code_execution: false,
		internal_docs: false
	};

	const researchTypes = [
		{ value: 'literature_review', label: 'Literature Review' },
		{ value: 'competitive_analysis', label: 'Competitive Analysis' },
		{ value: 'experiment_design', label: 'Experiment Design' },
		{ value: 'coding_research', label: 'Coding Research' }
	];

	async function createProject() {
		if (!topic.trim()) {
			error = 'Please enter a topic';
			return;
		}

		try {
			creating = true;
			error = '';

			const response = await fetch('/api/projects', {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				body: JSON.stringify({
					name: name.trim() || undefined,
					research_type: researchType,
					topic,
					language,
					domain: domain.trim() || undefined,
					tools_allowed: toolsAllowed,
					create_initial_session: true,
					context_limit_value: contextLimitValue
				})
			});

			if (!response.ok) {
				const detail = await response.json().catch(() => ({}));
				throw new Error(detail.detail || 'Failed to create project');
			}

			const data = await response.json();
			const initialSession = data.initial_session;
			if (initialSession?.id) {
				goto(`/sessions/${initialSession.id}`);
				return;
			}
			goto('/');
		} catch (e) {
			error = e instanceof Error ? e.message : 'Failed to create project';
		} finally {
			creating = false;
		}
	}
</script>

<svelte:head>
	<title>New Project - UFE Research Writer</title>
</svelte:head>

<div class="container">
	<div class="form-container">
		<h1>Create Project</h1>
		<p class="subtitle">Define project settings. A system prompt and first session will be generated automatically.</p>

		<form on:submit|preventDefault={createProject}>
			<div class="grid-two">
				<div class="form-group">
					<label for="name">Project Name</label>
					<input id="name" type="text" class="input" bind:value={name} placeholder="Optional project name" />
				</div>

				<div class="form-group">
					<label for="researchType">Research Type</label>
					<select id="researchType" class="input" bind:value={researchType}>
						{#each researchTypes as type}
							<option value={type.value}>{type.label}</option>
						{/each}
					</select>
				</div>
			</div>

			<div class="form-group">
				<label for="topic">Topic</label>
				<textarea
					id="topic"
					class="input textarea"
					bind:value={topic}
					placeholder="What exactly are you trying to research?"
					required
				></textarea>
			</div>

			<div class="grid-two">
				<div class="form-group">
					<label for="language">Language</label>
					<select id="language" class="input" bind:value={language}>
						<option value="en">English</option>
						<option value="mn">Mongolian</option>
					</select>
				</div>

				<div class="form-group">
					<label for="domain">Field / Domain</label>
					<input id="domain" type="text" class="input" bind:value={domain} placeholder="e.g., fintech, macroeconomics" />
				</div>
			</div>

			<div class="form-group">
				<label for="contextLimitValue">Session Context Limit (messages)</label>
				<input
					id="contextLimitValue"
					type="number"
					class="input"
					bind:value={contextLimitValue}
					min="20"
					max="300"
				/>
			</div>

			<div class="form-group">
				<label>Allowed Tools</label>
				<div class="tools-grid">
					<label class="tool-row">
						<input type="checkbox" bind:checked={toolsAllowed.web_browsing} />
						<span>Web Browsing</span>
					</label>
					<label class="tool-row">
						<input type="checkbox" bind:checked={toolsAllowed.pdf_reader} />
						<span>PDF Reader</span>
					</label>
					<label class="tool-row">
						<input type="checkbox" bind:checked={toolsAllowed.code_execution} />
						<span>Code Execution</span>
					</label>
					<label class="tool-row">
						<input type="checkbox" bind:checked={toolsAllowed.internal_docs} />
						<span>Internal Docs</span>
					</label>
				</div>
			</div>

			{#if error}
				<div class="error-message">{error}</div>
			{/if}

			<div class="button-group">
				<button type="submit" class="btn btn-primary" disabled={creating}>
					{creating ? 'Creating...' : 'Create Project'}
				</button>
				<a href="/" class="btn btn-secondary">Cancel</a>
			</div>
		</form>
	</div>
</div>

<style>
	.form-container {
		max-width: 860px;
		margin: 0 auto;
		border: 1px solid var(--color-border);
		border-radius: 12px;
		padding: 1.5rem;
		background: white;
	}

	.subtitle {
		margin-top: 0.35rem;
		margin-bottom: 1.25rem;
		color: var(--color-text-secondary);
	}

	.grid-two {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 1rem;
	}

	.form-group {
		margin-bottom: 1rem;
	}

	label {
		display: block;
		font-weight: 600;
		margin-bottom: 0.45rem;
	}

	.textarea {
		min-height: 100px;
		resize: vertical;
	}

	.tools-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 0.5rem;
		padding: 0.7rem;
		border: 1px solid var(--color-border);
		border-radius: 8px;
	}

	.tool-row {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		font-weight: 500;
		margin-bottom: 0;
	}

	.error-message {
		padding: 0.65rem;
		border: 1px solid var(--color-error);
		color: var(--color-error);
		border-radius: 8px;
		margin-bottom: 1rem;
	}

	.button-group {
		display: flex;
		gap: 0.75rem;
	}

	@media (max-width: 860px) {
		.grid-two {
			grid-template-columns: 1fr;
		}
	}
</style>
