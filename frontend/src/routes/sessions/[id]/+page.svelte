<script lang="ts">
	import { page } from '$app/stores';
	import { goto } from '$app/navigation';
	import { onMount, tick } from 'svelte';
	import { marked } from 'marked';
	import DOMPurify from 'dompurify';

	interface Message {
		id?: number;
		role: 'user' | 'assistant' | 'system';
		content: string;
		created_at?: string;
	}

	interface Session {
		id: string;
		project_id: string;
		title?: string;
		topic?: string;
		language: string;
		status: string;
		sequence_no?: number;
		context_limit_value?: number;
		context_used?: number;
	}

	interface Project {
		id: string;
		name: string;
		topic: string;
		research_type: string;
		language: string;
	}

	interface NoteDoc {
		id: string;
		title?: string;
		content_md: string;
		updated_at: string;
		version: number;
	}

	interface ReferenceItem {
		id: number;
		title: string;
		source_url?: string;
		source_type?: string;
		snippet?: string;
		created_at?: string;
		pinned: boolean;
	}

	interface SystemPrompt {
		generated_prompt: string;
		edited_prompt?: string;
		active_mode: 'generated' | 'edited';
		active_prompt: string;
	}

	let sessionId = $page.params.id;
	let session: Session | null = null;
	let project: Project | null = null;
	let projectSessions: Session[] = [];
	let messages: Message[] = [];
	let references: ReferenceItem[] = [];
	let note: NoteDoc | null = null;
	let systemPrompt: SystemPrompt | null = null;
	let context = { used: 0, limit: 80, percentage: 0 };

	let loading = true;
	let sending = false;
	let inputMessage = '';
	let chatContainer: HTMLDivElement;

	let noteDraft = '';
	let noteSaveStatus = 'Saved';
	let noteTimer: ReturnType<typeof setTimeout> | null = null;

	let promptDrawerOpen = false;
	let promptDraft = '';
	let promptSaveStatus = 'Saved';
	let promptTimer: ReturnType<typeof setTimeout> | null = null;

	let handoffNotice: { new_session_id: string } | null = null;

	onMount(async () => {
		await loadWorkspace();
		scrollToBottom();
	});

	$: if ($page.params.id !== sessionId) {
		sessionId = $page.params.id;
		loadWorkspace();
	}

	function renderMarkdown(content: string) {
		const html = marked.parse(content || '') as string;
		return DOMPurify.sanitize(html);
	}

	async function loadWorkspace() {
		try {
			loading = true;
			const response = await fetch(`/api/sessions/${sessionId}/workspace`);
			if (!response.ok) {
				throw new Error('Failed to load workspace');
			}
			const data = await response.json();
			session = data.session;
			project = data.project;
			projectSessions = data.project_sessions || [];
			messages = data.messages || [];
			references = data.references || [];
			note = data.note;
			noteDraft = note?.content_md || '';
			systemPrompt = data.system_prompt;
			promptDraft = systemPrompt?.edited_prompt || systemPrompt?.generated_prompt || '';
			context = data.context || context;
			handoffNotice = null;
			await tick();
			scrollToBottom();
		} catch (e) {
			console.error(e);
		} finally {
			loading = false;
		}
	}

	function scrollToBottom() {
		if (chatContainer) {
			chatContainer.scrollTop = chatContainer.scrollHeight;
		}
	}

	async function sendMessage() {
		if (!inputMessage.trim() || sending || !session) return;

		const content = inputMessage.trim();
		inputMessage = '';
		messages = [...messages, { role: 'user', content, created_at: new Date().toISOString() }];
		await tick();
		scrollToBottom();

		try {
			sending = true;
			const response = await fetch(`/api/sessions/${session.id}/agent-chat`, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ content })
			});
			if (!response.ok) {
				throw new Error('Chat failed');
			}
			const data = await response.json();
			if (data.content) {
				messages = [...messages, { role: 'assistant', content: data.content, created_at: new Date().toISOString() }];
			}
			if (data.references?.length) {
				references = [...data.references, ...references];
			}
			if (data.context) {
				context = data.context;
			}
			if (data.handoff_created && data.new_session_id) {
				handoffNotice = { new_session_id: data.new_session_id };
			}
			await tick();
			scrollToBottom();
		} catch (e) {
			messages = [
				...messages,
				{ role: 'assistant', content: 'Failed to send message. Please try again.', created_at: new Date().toISOString() }
			];
		} finally {
			sending = false;
		}
	}

	async function selectSession(event: Event) {
		const value = (event.target as HTMLSelectElement).value;
		if (!value || value === sessionId) return;
		await goto(`/sessions/${value}`);
	}

	async function createNewSession() {
		if (!project || !session) return;
		const response = await fetch(`/api/projects/${project.id}/sessions`, {
			method: 'POST',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ context_limit_value: context.limit })
		});
		if (!response.ok) return;
		const data = await response.json();
		if (data.session?.id) {
			await goto(`/sessions/${data.session.id}`);
		}
	}

	function scheduleNoteAutosave() {
		noteSaveStatus = 'Saving...';
		if (noteTimer) clearTimeout(noteTimer);
		noteTimer = setTimeout(() => {
			saveNote(true);
		}, 800);
	}

	async function saveNote(autosave = false) {
		if (!session) return;
		try {
			const response = await fetch(`/api/sessions/${session.id}/note`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					content_md: noteDraft,
					title: note?.title || 'Research Notes'
				})
			});
			if (!response.ok) throw new Error('Failed to save note');
			const data = await response.json();
			note = data.note;
			noteSaveStatus = autosave ? 'Autosaved' : 'Saved';
		} catch (e) {
			noteSaveStatus = 'Save failed';
		}
	}

	function schedulePromptAutosave() {
		promptSaveStatus = 'Saving...';
		if (promptTimer) clearTimeout(promptTimer);
		promptTimer = setTimeout(() => {
			savePrompt(true);
		}, 900);
	}

	async function savePrompt(autosave = false) {
		if (!project) return;
		try {
			const response = await fetch(`/api/projects/${project.id}/system-prompt`, {
				method: 'PUT',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ prompt: promptDraft, autosave })
			});
			if (!response.ok) {
				const detail = await response.json().catch(() => ({}));
				throw new Error(detail.detail || 'Save failed');
			}
			const data = await response.json();
			systemPrompt = {
				generated_prompt: data.generated_prompt,
				edited_prompt: data.edited_prompt,
				active_mode: data.active_mode,
				active_prompt: data.active_prompt
			};
			promptSaveStatus = autosave ? 'Autosaved' : 'Saved';
		} catch (e) {
			promptSaveStatus = e instanceof Error ? e.message : 'Save failed';
		}
	}

	async function resetPrompt() {
		if (!project) return;
		const response = await fetch(`/api/projects/${project.id}/system-prompt/reset`, { method: 'POST' });
		if (!response.ok) return;
		const data = await response.json();
		systemPrompt = {
			generated_prompt: data.generated_prompt,
			edited_prompt: data.edited_prompt,
			active_mode: data.active_mode,
			active_prompt: data.active_prompt
		};
		promptDraft = data.generated_prompt || '';
		promptSaveStatus = 'Reset to generated';
	}

	async function togglePin(reference: ReferenceItem) {
		const response = await fetch(`/api/references/${reference.id}`, {
			method: 'PATCH',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ pinned: !reference.pinned })
		});
		if (!response.ok) return;
		reference.pinned = !reference.pinned;
		references = [...references].sort((a, b) => Number(b.pinned) - Number(a.pinned));
	}

	function formatTime(value?: string) {
		if (!value) return '';
		const date = new Date(value + (value.endsWith('Z') ? '' : 'Z'));
		return date.toLocaleString();
	}
</script>

<svelte:head>
	<title>{project ? `${project.name} Workspace` : 'Workspace'}</title>
</svelte:head>

{#if loading}
	<div class="workspace-loading">Loading workspace...</div>
{:else}
	<div class="workspace">
		<aside class="pane chat-pane">
			<div class="pane-header">
				<h2>Main Chat</h2>
				{#if project}
					<div class="sub">{project.name}</div>
				{/if}
			</div>

			<div class="session-controls">
				<select class="input" on:change={selectSession} bind:value={sessionId}>
					{#each projectSessions as s}
						<option value={s.id}>{s.title || `Session ${s.sequence_no || ''}`}</option>
					{/each}
				</select>
				<button class="btn btn-secondary" on:click={createNewSession}>New Session</button>
			</div>

			<div class="meter-wrap">
				<div class="meter-label">
					<span>Context usage</span>
					<span>{context.used}/{context.limit}</span>
				</div>
				<div class="meter-track">
					<div class="meter-fill" style={`width: ${Math.min(100, context.percentage)}%`}></div>
				</div>
			</div>

			{#if handoffNotice}
				<div class="handoff-banner">
					<span>Session limit reached. New session created.</span>
					<button class="btn btn-primary" on:click={() => goto(`/sessions/${handoffNotice?.new_session_id}`)}>
						Open Next Session
					</button>
				</div>
			{/if}

			<div class="chat-list" bind:this={chatContainer}>
				{#each messages as message}
					<div class={`message ${message.role}`}>
						<div class="role">{message.role}</div>
						<div class="content markdown" data-role={message.role}>
							{@html renderMarkdown(message.content)}
						</div>
					</div>
				{/each}
			</div>

			<div class="composer">
				<textarea
					class="input"
					rows="4"
					bind:value={inputMessage}
					placeholder="Ask the assistant..."
					on:keydown={(e) => {
						if (e.key === 'Enter' && !e.shiftKey) {
							e.preventDefault();
							sendMessage();
						}
					}}
				></textarea>
				<button class="btn btn-primary" on:click={sendMessage} disabled={sending}>
					{sending ? 'Sending...' : 'Send'}
				</button>
			</div>
		</aside>

		<section class="pane note-pane">
			<div class="pane-header with-actions">
				<h2>Notepad</h2>
				<div class="save-state">{noteSaveStatus}</div>
			</div>
			<p class="note-subtext">Markdown notes with autosave. Use headings, checklists, and code blocks.</p>

			<div class="note-editor-wrap">
				<textarea
					class="note-editor"
					bind:value={noteDraft}
					on:input={scheduleNoteAutosave}
					placeholder="# Plan\n\n- [ ] Next task\n\n```python\nprint('hello')\n```"
				></textarea>
			</div>

			<div class="note-actions">
				<button class="btn btn-secondary" on:click={() => saveNote(false)}>Save Now</button>
			</div>

			<div class="note-preview markdown">
				{@html renderMarkdown(noteDraft)}
			</div>
		</section>

		<aside class="pane right-pane">
			<div class="right-section">
				<div class="pane-header with-actions">
					<h2>System Prompt</h2>
					<button class="btn btn-secondary" on:click={() => (promptDrawerOpen = !promptDrawerOpen)}>
						{promptDrawerOpen ? 'Hide' : 'Show'}
					</button>
				</div>

				{#if promptDrawerOpen}
					<div class="prompt-drawer">
						<textarea
							class="prompt-editor"
							bind:value={promptDraft}
							on:input={schedulePromptAutosave}
						></textarea>
						<div class="prompt-actions">
							<div class="save-state">{promptSaveStatus}</div>
							<div class="row-actions">
								<button class="btn btn-secondary" on:click={resetPrompt}>Reset to generated</button>
								<button class="btn btn-primary" on:click={() => savePrompt(false)}>Save</button>
							</div>
						</div>
					</div>
				{/if}
			</div>

			<div class="right-section refs-section">
				<div class="pane-header">
					<h2>References</h2>
				</div>
				<div class="refs-list">
					{#if references.length === 0}
						<p class="empty">No references captured yet.</p>
					{:else}
						{#each references as ref}
							<div class="ref-item {ref.pinned ? 'pinned' : ''}">
								<div class="ref-head">
									<strong>{ref.title || 'Reference'}</strong>
									<button class="btn btn-secondary btn-xs" on:click={() => togglePin(ref)}>
										{ref.pinned ? 'Unpin' : 'Pin'}
									</button>
								</div>
								{#if ref.source_url}
									<a href={ref.source_url} target="_blank" rel="noopener noreferrer" class="ref-url">
										{ref.source_url}
									</a>
								{/if}
								{#if ref.snippet}
									<p class="ref-snippet">{ref.snippet}</p>
								{/if}
								<div class="ref-time">{formatTime(ref.created_at)}</div>
							</div>
						{/each}
					{/if}
				</div>
			</div>
		</aside>
	</div>
{/if}

<style>
	.workspace-loading {
		max-width: 980px;
		margin: 2rem auto;
		padding: 2rem;
		text-align: center;
		border: 1px solid var(--color-border);
		border-radius: 12px;
		background: white;
	}

	.workspace {
		display: grid;
		grid-template-columns: 320px minmax(540px, 1fr) 360px;
		gap: 0.75rem;
		height: calc(100vh - 120px);
		padding: 0 0.75rem;
	}

	.pane {
		border: 1px solid var(--color-border);
		border-radius: 12px;
		background: #fff;
		display: flex;
		flex-direction: column;
		min-height: 0;
	}

	.pane-header {
		padding: 0.75rem 0.9rem;
		border-bottom: 1px solid var(--color-border);
	}

	.pane-header h2 {
		font-size: 0.98rem;
	}

	.pane-header .sub {
		font-size: 0.78rem;
		margin-top: 0.18rem;
		color: var(--color-text-secondary);
	}

	.with-actions {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.6rem;
	}

	.session-controls {
		display: grid;
		grid-template-columns: 1fr auto;
		gap: 0.45rem;
		padding: 0.7rem 0.9rem;
		border-bottom: 1px solid var(--color-border);
	}

	.meter-wrap {
		padding: 0.7rem 0.9rem;
		border-bottom: 1px solid var(--color-border);
	}

	.meter-label {
		display: flex;
		justify-content: space-between;
		font-size: 0.76rem;
		margin-bottom: 0.4rem;
		color: var(--color-text-secondary);
	}

	.meter-track {
		height: 8px;
		background: #edf2f7;
		border-radius: 999px;
		overflow: hidden;
	}

	.meter-fill {
		height: 100%;
		background: linear-gradient(90deg, #2b6cb0, #16a34a);
	}

	.handoff-banner {
		margin: 0.65rem 0.9rem;
		padding: 0.65rem;
		border: 1px solid #fde68a;
		border-radius: 8px;
		background: #fffbeb;
		display: flex;
		flex-direction: column;
		gap: 0.4rem;
	}

	.chat-list {
		flex: 1;
		overflow-y: auto;
		padding: 0.8rem;
		display: flex;
		flex-direction: column;
		gap: 0.6rem;
	}

	.message {
		border: 1px solid var(--color-border);
		border-radius: 10px;
		padding: 0.65rem;
	}

	.message.user {
		background: #f8fafc;
	}

	.message.assistant {
		background: #fff;
	}

	.message .role {
		font-size: 0.72rem;
		text-transform: uppercase;
		font-weight: 700;
		letter-spacing: 0.03em;
		color: var(--color-text-secondary);
		margin-bottom: 0.35rem;
	}

	.markdown :global(h1),
	.markdown :global(h2),
	.markdown :global(h3) {
		margin-top: 0.55rem;
		margin-bottom: 0.35rem;
	}

	.markdown :global(p),
	.markdown :global(li),
	.markdown :global(code) {
		font-size: 0.9rem;
	}

	.markdown :global(pre) {
		background: #f8fafc;
		padding: 0.6rem;
		border-radius: 8px;
		overflow-x: auto;
	}

	.composer {
		padding: 0.75rem;
		border-top: 1px solid var(--color-border);
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}

	.note-pane {
		overflow: hidden;
	}

	.note-subtext {
		padding: 0.6rem 0.9rem;
		color: var(--color-text-secondary);
		font-size: 0.82rem;
		border-bottom: 1px solid var(--color-border);
	}

	.note-editor-wrap {
		padding: 0.75rem;
	}

	.note-editor {
		width: 100%;
		min-height: 260px;
		resize: vertical;
		padding: 0.75rem;
		border: 1px solid var(--color-border);
		border-radius: 8px;
		font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
	}

	.note-actions {
		padding: 0 0.75rem 0.5rem 0.75rem;
	}

	.note-preview {
		margin: 0 0.75rem 0.75rem 0.75rem;
		padding: 0.75rem;
		border: 1px solid var(--color-border);
		border-radius: 8px;
		background: #f8fafc;
		overflow: auto;
		flex: 1;
	}

	.right-pane {
		overflow: hidden;
	}

	.right-section {
		border-bottom: 1px solid var(--color-border);
	}

	.right-section:last-child {
		border-bottom: none;
		flex: 1;
		min-height: 0;
	}

	.prompt-drawer {
		padding: 0.75rem;
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}

	.prompt-editor {
		min-height: 180px;
		resize: vertical;
		width: 100%;
		padding: 0.65rem;
		border: 1px solid var(--color-border);
		border-radius: 8px;
		font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;
	}

	.prompt-actions {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 0.5rem;
	}

	.row-actions {
		display: flex;
		gap: 0.45rem;
	}

	.save-state {
		font-size: 0.75rem;
		color: var(--color-text-secondary);
	}

	.refs-section {
		display: flex;
		flex-direction: column;
		min-height: 0;
	}

	.refs-list {
		padding: 0.75rem;
		overflow-y: auto;
		display: flex;
		flex-direction: column;
		gap: 0.55rem;
	}

	.ref-item {
		border: 1px solid var(--color-border);
		border-radius: 8px;
		padding: 0.6rem;
		background: #fff;
	}

	.ref-item.pinned {
		border-color: #f59e0b;
		background: #fffaf0;
	}

	.ref-head {
		display: flex;
		justify-content: space-between;
		gap: 0.4rem;
		align-items: center;
	}

	.btn-xs {
		padding: 0.2rem 0.45rem;
		font-size: 0.72rem;
	}

	.ref-url {
		display: block;
		font-size: 0.77rem;
		margin-top: 0.35rem;
		color: var(--color-primary);
		word-break: break-all;
	}

	.ref-snippet {
		font-size: 0.8rem;
		margin-top: 0.35rem;
		color: var(--color-text-secondary);
	}

	.ref-time {
		margin-top: 0.35rem;
		font-size: 0.7rem;
		color: var(--color-text-secondary);
	}

	.empty {
		font-size: 0.85rem;
		color: var(--color-text-secondary);
	}

	@media (max-width: 1200px) {
		.workspace {
			grid-template-columns: 1fr;
			height: auto;
		}

		.pane {
			min-height: 520px;
		}
	}
</style>
