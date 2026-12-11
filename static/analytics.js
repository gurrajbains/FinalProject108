(() => {
    'use strict';
    // Use the existing authenticated API helper from common.js.
    showWelcome(document.getElementById('welcome'));
    const byId = id => document.getElementById(id);
    const period = byId('analyticsDays');
    const status = byId('analyticsStatus');
    const refreshButton = byId('refreshAnalytics');
    let requestNumber = 0;

    function element(tag, text, className) {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        if (className) node.className = className;
        return node;
    }

    function displayNumber(value) {
        return Number(value).toLocaleString();
    }

    // Render totals from saved database activity, not sample values.
    function render(data) {
        const t = data.totals;
        byId('analyticsLevel').textContent = `Level ${t.level}`;
        byId('analyticsXP').textContent = `${displayNumber(t.xp)} total XP earned`;
        byId('analyticsLevelDetail').textContent = `${t.level_xp} / ${t.xp_per_level} XP toward Level ${t.level + 1}`;
        byId('analyticsLevelProgress').max = t.xp_per_level;
        byId('analyticsLevelProgress').value = t.level_xp;
        const metrics = byId('analyticsMetrics');
        metrics.replaceChildren();
        for (const [label, value, note] of [
            ['Posts', t.posts, 'Updates shared'], ['Comments', t.comments, 'Comments written'],
            ['Quests claimed', t.quests, 'Rewards collected'], ['Activity streak', t.streak, 'Consecutive active days'],
            ['Likes received', t.likes_received, 'Current votes from others'], ['Dislikes received', t.dislikes_received, 'Current votes from others']
        ]) {
            const card = element('article', undefined, 'analytics-metric');
            card.append(element('p', label), element('strong', displayNumber(value)), element('small', note));
            metrics.append(card);
        }
        byId('analyticsRange').textContent = `${data.start} to ${data.end} · UTC`;
        renderActivity(data.activity);
        renderCategories(data.categories);
        byId('analyticsData').hidden = false;
    }

    // Build a grouped bar chart using CSS so no external chart library is needed.
    function renderActivity(rows) {
        const target = byId('analyticsChart');
        const table = byId('analyticsRows');
        target.replaceChildren();
        table.replaceChildren();
        const series = ['posts', 'comments', 'quests'];
        const max = Math.max(1, ...rows.flatMap(row => series.map(key => row[key])));
        const scale = element('p', `Scale: 0–${max} activities per day`, 'analytics-note');
        const graph = element('div', undefined, 'analytics-graph');
        graph.style.gridTemplateColumns = `repeat(${rows.length}, minmax(36px, 1fr))`;
        for (const row of rows) {
            const group = element('div', undefined, 'analytics-day');
            const bars = element('div', undefined, 'analytics-bars');
            bars.setAttribute('aria-hidden', 'true');
            for (const key of series) {
                const track = element('div', undefined, 'analytics-bar-track');
                const bar = element('div', undefined, `analytics-bar bar-${key}`);
                bar.style.height = `${row[key] / max * 100}%`;
                bar.title = `${row.day}: ${row[key]} ${key}`;
                track.append(bar);
                bars.append(track);
            }
            group.append(bars, element('span', row.day.slice(5), 'analytics-day-label'));
            graph.append(group);
            const tr = element('tr');
            for (const value of [row.day, row.posts, row.comments, row.quests, row.xp]) tr.append(element('td', value));
            table.append(tr);
        }
        target.append(scale, graph);
        if (rows.every(row => series.every(key => row[key] === 0))) {
            target.append(element('p', 'No activity in this period yet.', 'analytics-note'));
        }
    }

    function renderCategories(categories) {
        const target = byId('analyticsCategories');
        target.replaceChildren();
        const total = categories.reduce((sum, item) => sum + item.count, 0);
        for (const item of categories) {
            const row = element('div', undefined, 'analytics-category');
            const heading = element('div', undefined, 'analytics-category-heading');
            heading.append(element('span', item.name), element('strong', displayNumber(item.count)));
            const bar = element('progress');
            bar.max = total || 1;
            bar.value = item.count;
            bar.setAttribute('aria-label', `${item.name}: ${item.count} of ${total} posts`);
            row.append(heading, bar);
            target.append(row);
        }
        byId('analyticsCategoryTotal').textContent = `${total} posts in this period`;
    }

    // Ignore stale responses when the user changes the selected date range.
    async function refresh() {
        const version = ++requestNumber;
        refreshButton.disabled = true;
        status.textContent = 'Loading your analytics...';
        try {
            const data = await api(`/api/analytics?days=${encodeURIComponent(period.value)}`);
            if (version !== requestNumber) return;
            render(data);
            status.textContent = '';
        } catch (error) {
            if (version !== requestNumber) return;
            status.textContent = `Unable to load analytics: ${error.message}`;
        } finally {
            if (version === requestNumber) refreshButton.disabled = false;
        }
    }
    period.addEventListener('change', refresh);
    refreshButton.addEventListener('click', refresh);
    window.addEventListener('focus', refresh);
    refresh();
})();
