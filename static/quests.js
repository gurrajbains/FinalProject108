// Use the existing authenticated API helper in common.js.
(() => {
    const list = document.getElementById('questList');
    const summary = document.getElementById('questSummary');
    const message = document.getElementById('questMessage');
    if (!list && !summary) return;
    let busy = false;

    function text(tag, value, className) {
        const node = document.createElement(tag);
        node.textContent = value;
        if (className) node.className = className;
        return node;
    }

    function render(data) {
        if (summary) {
            const claimed = data.quests.filter(q => q.claimed).length;
            summary.textContent = `${claimed}/${data.quests.length} rewards claimed · Level ${data.level}`;
        }
        if (!list) return;
        document.getElementById('questLevel').textContent = `Level ${data.level}`;
        document.getElementById('questXP').textContent = `${data.total_xp} total XP · ${data.level_xp}/${data.xp_per_level} XP to next level`;
        const level = document.getElementById('levelProgress');
        level.max = data.xp_per_level;
        level.value = data.level_xp;
        document.getElementById('questDay').textContent = `Quest date: ${data.day} (UTC)`;
        list.replaceChildren();
        for (const q of data.quests) {
            const card = document.createElement('article');
            card.className = 'card quest-card';
            const heading = document.createElement('div');
            heading.className = 'quest-heading';
            heading.append(text('h3', q.title), text('span', `+${q.xp} XP`, 'quest-reward'));
            const progress = document.createElement('progress');
            progress.max = q.target;
            progress.value = q.progress;
            progress.setAttribute('aria-label', q.title);
            const claim = text('button', q.claimed ? 'Claimed' : q.complete ? 'Claim XP' : 'In progress');
            claim.type = 'button';
            claim.disabled = q.claimed || !q.complete;
            claim.addEventListener('click', () => claimReward(q.key, data.day, claim));
            card.append(heading, text('p', q.description), progress,
                text('p', `${q.progress}/${q.target} completed`), claim);
            list.append(card);
        }
    }

    async function refresh() {
        if (busy) return;
        busy = true;
        try {
            render(await api('/api/quests'));
            if (message) message.textContent = '';
        } catch (error) {
            if (message) message.textContent = error.message;
            if (summary) summary.textContent = 'Unable to load quests. Try the quests page.';
        } finally { busy = false; }
    }

    async function claimReward(key, day, button) {
        if (busy) return;
        busy = true;
        button.disabled = true;
        try {
            const data = await api(`/api/quests/${encodeURIComponent(key)}/claim`, {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({day})
            });
            render(data);
            message.textContent = 'Reward claimed!';
        } catch (error) {
            message.textContent = error.message;
            button.disabled = false;
        } finally { busy = false; }
    }

    if (list) showWelcome(document.getElementById('welcome'));
    document.getElementById('refreshQuests')?.addEventListener('click', refresh);
    window.addEventListener('focus', refresh);
    document.addEventListener('community-updated', refresh);
    refresh();
})();
