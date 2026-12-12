// Connect the community feed to the Flask API using common.js.
showWelcome(document.getElementById('welcome'));
const postForm = document.getElementById('postForm');
const feed = document.getElementById('feed');
const categoryFilter = document.getElementById('feedCategory');
const status = document.getElementById('feedStatus');
const loadMore = document.getElementById('loadMore');
const sentinel = document.getElementById('feedEnd');
const allfeed = document.getElementById('allFeed');
const followingfeed = document.getElementById('followingFeed');
let feedType = 'all'; // Default feed type is everyone 
let cursor = null;
let loading = false;
let hasMore = true;
let generation = 0;

function element(tag, content, className) {
    const node = document.createElement(tag);
    if (content !== undefined) node.textContent = content;
    if (className) node.className = className;
    return node;
}
function button(label, handler) {
    const node = element('button', label);
    node.type = 'button';
    node.addEventListener('click', handler);
    return node;
}
function write(url, method, body) {
    return api(url, {method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
}
function notifyActivity() {
    document.dispatchEvent(new Event('community-updated'));
}
function displayTime(value) {
    return new Date(value).toLocaleString();
}
function showError(error) {
    status.textContent = error.message || 'Something went wrong.';
}
async function runAction(control, action) {
    if (control.disabled) return;
    control.disabled = true;
    status.textContent = '';
    try { await action(); }
    catch (error) { showError(error); }
    finally { control.disabled = false; }
}

function renderPost(post) {
    const card = element('article', undefined, 'card feed-post');
    card.dataset.postId = post.id;
    const author = element('strong');
    const authorLink = element('a', post.author.username);
    authorLink.href = `/profile/${encodeURIComponent(post.author.username)}`;
     // Adds reference to the author's profile page when clicked and we encode the username to ensure it is safe for use in a URL :)

        author.appendChild(authorLink);
            const details = element('small', `${post.category} · ${displayTime(post.createdAt)}`);
            const content = element('p', post.content);
            const actions = element('div', undefined, 'actions');
            const commentArea = element('section', undefined, 'comment-area');

    commentArea.hidden = true;
    let reacting = false;
    const like = button('', () => react(1));
    const dislike = button('', () => react(-1));
    const comments = button('', async () => {
        if (!commentArea.hidden) { commentArea.hidden = true; return; }
        commentArea.hidden = false;
        await runAction(comments, loadComments);
    });
    function updateCounts() {
        like.textContent = `Like (${post.likes})`;
        dislike.textContent = `Dislike (${post.dislikes})`;
        like.setAttribute('aria-pressed', String(post.my_reaction === 1));
        dislike.setAttribute('aria-pressed', String(post.my_reaction === -1));
        comments.textContent = `Comments (${post.comment_count})`;
    }
    async function react(value) {
        if (reacting) return;
        reacting = true;
        like.disabled = dislike.disabled = true;
        try {
            post = await write(`/api/posts/${post.id}/reaction`, 'POST', {value: post.my_reaction === value ? 0 : value});
            updateCounts();
        } catch (error) { showError(error); }
        finally { reacting = false; like.disabled = dislike.disabled = false; }
    }
    actions.append(like, dislike, comments);
    if (post.is_mine) {
        const edit = button('Edit', () => {
            const replacement = window.prompt('Edit your post:', post.content);
            if (replacement === null || !replacement.trim()) return;
            if (replacement.trim().length > 1000) { status.textContent = 'Posts must be 1000 characters or fewer.'; return; }
            runAction(edit, async () => {
                post = await write(`/api/posts/${post.id}`, 'PATCH', {content: replacement.trim()});
                content.textContent = post.content;
                updateCounts();
            });
        });
        const remove = button('Delete', () => {
            if (!window.confirm('Delete this post and its comments?')) return;
            runAction(remove, async () => {
                await api(`/api/posts/${post.id}`, {method: 'DELETE'});
                card.remove();
                notifyActivity();
                if (!feed.children.length && !hasMore) status.textContent = 'No posts in this category yet.';
            });
        });
        actions.append(edit, remove);
    }
    const commentList = element('div');
    const commentForm = element('form', undefined, 'comment-form');
    const commentInput = element('textarea');
    commentInput.required = true;
    commentInput.maxLength = 500;
    commentInput.placeholder = 'Write a comment...';
    commentInput.setAttribute('aria-label', 'Comment text');
    const submitComment = element('button', 'Send comment');
    submitComment.type = 'submit';
    commentForm.append(commentInput, submitComment);
    commentArea.append(commentList, commentForm);
    commentForm.addEventListener('submit', event => {
        event.preventDefault();
        const value = commentInput.value.trim();
        if (!value) return;
        runAction(submitComment, async () => {
            await write(`/api/posts/${post.id}/comments`, 'POST', {content: value});
            commentInput.value = '';
            notifyActivity();
            await loadComments();
        });
    });
    async function loadComments() {
        const rows = await api(`/api/posts/${post.id}/comments`);
        commentList.replaceChildren();
        post.comment_count = rows.length;
        updateCounts();
        if (!rows.length) commentList.append(element('p', 'No comments yet.'));
        for (const row of rows) {
            const comment = element('div', undefined, 'feed-comment');
            comment.append(element('strong', row.author.username), element('small', displayTime(row.createdAt)), element('p', row.content));
            if (currentUserId === row.author.id) {
                const remove = button('Delete comment', () => {
                    if (!window.confirm('Delete this comment?')) return;
                    runAction(remove, async () => {
                        await api(`/api/comments/${row.id}`, {method: 'DELETE'});
                        notifyActivity();
                        await loadComments();
                    });
                });
                comment.append(remove);
            }
            commentList.append(comment);
        }
    }
    updateCounts();
    card.append(author, details, content, actions, commentArea);
    return card;
}

let currentUserId = null;
async function loadPosts() {
    if (loading || !hasMore) return;
    loading = true;
    const version = generation;
    loadMore.disabled = true;
    status.textContent = 'Loading posts...';
    try {
        const params = new URLSearchParams({
                limit: '10',
                feed: feedType
            }); // Include feedType in the request parameters
        
        if (categoryFilter.value) params.set('category', categoryFilter.value);
        if (cursor !== null) params.set('before', String(cursor));
        const result = await api(`/api/posts?${params}`);
        if (version !== generation) return;
        for (const post of result.posts) {
            if (!feed.querySelector(`[data-post-id="${post.id}"]`)) feed.append(renderPost(post));
        }
        cursor = result.next_before;
        hasMore = cursor !== null;
       // Display a message when the selected feed is empty
        if (!feed.children.length) {
            status.textContent = feedType === 'following'
                ? 'No posts from people you follow yet.'
                : 'No posts in this category yet.';
        } else if (!hasMore) {
            status.textContent = 'You have reached the end of the feed.';
        } else {
    status.textContent = '';
}
    } catch (error) {
        if (version === generation) showError(error);
    } finally {
        if (version === generation) {
            loading = false;
            loadMore.disabled = false;
            loadMore.hidden = !hasMore;
        }
    }
}
function resetFeed() {
    generation++;
    cursor = null;
    hasMore = true;
    loading = false;
    feed.replaceChildren();
    loadMore.hidden = true;
    return loadPosts();
}
// Switch between everyone and following feeds
function switchFeed(type) {
    feedType = type;
    allFeed.classList.toggle('active', type ==='all');
    followingFeed.classList.toggle(
        'active', type === 'following'
    );
    allFeed.setAttribute(
        'aria-pressed',String(type ==='all')
    );
    followingFeed.setAttribute(
        'aria-pressed',String(type === 'following')
    );

    return resetFeed();
}

// Handle feed button clicks
allFeed.addEventListener('click', () => switchFeed('all'));

followingFeed.addEventListener(
    'click', () => switchFeed('following')
);
categoryFilter.addEventListener('change', resetFeed);
loadMore.addEventListener('click', loadPosts);
postForm.addEventListener('submit', event => {
    event.preventDefault();
    const content = document.getElementById('postContent');
    const category = document.getElementById('category');
    const submit = postForm.querySelector('button[type="submit"]');
    if (!content.value.trim()) return;
    runAction(submit, async () => {
        await write('/api/posts', 'POST', {content: content.value.trim(), category: category.value});
        postForm.reset();
        categoryFilter.value = '';
        notifyActivity();
        await switchFeed('all'); // Refresh the all feed type after posting
    });
});
async function initializeFeed(){
    try {
        const user = await api('/api/me');
        currentUserId = user.id;
        await resetFeed();
        if ('IntersectionObserver' in window) {
            const observer = new IntersectionObserver(entries => {
                if (entries.some(entry => entry.isIntersecting)) loadPosts();
            }, {rootMargin: '120px'});
            observer.observe(sentinel);
        }
    } catch (error) { showError(error); }
}
initializeFeed();
