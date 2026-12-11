// Post cards and post lists, shared by Home, Explore, and Profile (loaded after layout.js).

// Build one post card with like, dislike, comment, and delete actions.
function createPostCard(post) {
    const card = el("article", "card");

    // Author, category, and time
    const head = el("div", "post-head");
    head.appendChild(createAvatar(post.author));

    const who = el("div", "post-who");
    const name = el("a", "post-author", post.author.name);
    name.href = profileUrl(post.author.username);
    who.append(name, el("small", "", `@${post.author.username} · ${post.category} · ${formatTime(post.createdAt)}`));
    head.appendChild(who);
    card.appendChild(head);

    card.appendChild(el("p", "", post.content));

    // Actions
    const actions = el("div", "actions");
    const likeButton = el("button");
    const dislikeButton = el("button");
    const commentButton = el("button");
    for (const button of [likeButton, dislikeButton, commentButton]) button.type = "button";
    actions.append(likeButton, dislikeButton, commentButton);

    if (post.is_mine) {
        const deleteButton = el("button", "danger", "Delete");
        deleteButton.type = "button";
        deleteButton.addEventListener("click", async () => {
            if (!confirm("Delete this post? This can't be undone.")) return;
            try {
                await api("/api/posts/" + post.id, {method: "DELETE"});
                card.remove();
                document.dispatchEvent(new Event('community-updated'));
            } catch (error) {
                note.textContent = error.message;
            }
        });
        actions.appendChild(deleteButton);
    }

    const note = el("small", "error");
    card.append(actions, note);

    // Update the counts and highlight whatever the user picked.
    function refresh(updated) {
        post = updated;
        likeButton.textContent = `Like (${post.likes})`;
        dislikeButton.textContent = `Dislike (${post.dislikes})`;
        commentButton.textContent = `Comment (${post.comment_count})`;
        likeButton.classList.toggle("active", post.my_reaction === 1);
        dislikeButton.classList.toggle("active", post.my_reaction === -1);
    }

    // Clicking the same reaction again removes it.
    async function react(value) {
        note.textContent = "";
        try {
            refresh(await api(`/api/posts/${post.id}/reaction`, {
                method: "POST",
                headers: JSON_HEADERS,
                body: JSON.stringify({value: post.my_reaction === value ? 0 : value})
            }));
        } catch (error) {
            note.textContent = error.message;
        }
    }

    likeButton.addEventListener("click", () => react(1));
    dislikeButton.addEventListener("click", () => react(-1));

    // Comments (loaded the first time the panel is opened)
    const commentsBox = el("div", "comments");
    commentsBox.hidden = true;
    const commentList = el("div");
    const commentForm = el("form", "comment-form");
    const commentInput = el("input", "field");
    commentInput.maxLength = 500;
    commentInput.placeholder = "Write a comment...";
    commentInput.setAttribute("aria-label", "Write a comment");
    commentInput.required = true;
    const commentSubmit = el("button", "", "Reply");
    commentSubmit.type = "submit";
    commentForm.append(commentInput, commentSubmit);
    commentsBox.append(commentList, commentForm);
    card.appendChild(commentsBox);

    function commentRow(comment) {
        const row = el("div", "comment");
        row.appendChild(createAvatar(comment.author, "small"));

        const text = el("div", "comment-text");
        const author = el("a", "", comment.author.name);
        author.href = profileUrl(comment.author.username);
        text.append(author, el("small", "", formatTime(comment.createdAt)), el("div", "", comment.content));
        row.appendChild(text);

        if (comment.author.id === window.ME.id) {
            const remove = el("button", "danger", "Delete");
            remove.type = "button";
            remove.addEventListener("click", async () => {
                try {
                    await api("/api/comments/" + comment.id, {method: "DELETE"});
                    row.remove();
                    document.dispatchEvent(new Event('community-updated'));
                    refresh({...post, comment_count: post.comment_count - 1});
                } catch (error) {
                    note.textContent = error.message;
                }
            });
            row.appendChild(remove);
        }
        return row;
    }

    let commentsLoaded = false;
    commentButton.addEventListener("click", async () => {
        commentsBox.hidden = !commentsBox.hidden;
        if (commentsBox.hidden || commentsLoaded) return;
        try {
            const comments = await api(`/api/posts/${post.id}/comments`);
            comments.forEach(comment => commentList.appendChild(commentRow(comment)));
            commentsLoaded = true;
        } catch (error) {
            note.textContent = error.message;
        }
    });

    commentForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const content = commentInput.value.trim();
        if (!content) return;
        commentSubmit.disabled = true;
        try {
            const comment = await api(`/api/posts/${post.id}/comments`, {
                method: "POST",
                headers: JSON_HEADERS,
                body: JSON.stringify({content})
            });
            commentList.appendChild(commentRow(comment));
            commentInput.value = "";
            document.dispatchEvent(new Event('community-updated'));
            refresh({...post, comment_count: post.comment_count + 1});
        } catch (error) {
            note.textContent = error.message;
        } finally {
            commentSubmit.disabled = false;
        }
    });

    refresh(post);
    return card;
}

// A list of post cards that loads 10 at a time. Pass the list element, the "Load more" button,
// and the text to show when there are no posts.
function PostList(listElement, moreButton, emptyText) {
    let params = {};
    let nextBefore = null;

    function clearEmpty() {
        const empty = listElement.querySelector(".empty");
        if (empty) empty.remove();
    }

    async function load(reset) {
        if (reset) {
            listElement.replaceChildren();
            nextBefore = null;
        }

        const query = new URLSearchParams({limit: 10, ...params});
        if (!reset && nextBefore) query.set("before", nextBefore);

        try {
            const data = await api("/api/posts?" + query);
            data.posts.forEach(post => listElement.appendChild(createPostCard(post)));
            nextBefore = data.next_before;
            moreButton.hidden = nextBefore === null;

            if (reset && data.posts.length === 0) listElement.appendChild(el("p", "empty", emptyText));
        } catch (error) {
            listElement.appendChild(el("p", "error", "Unable to load posts: " + error.message));
            moreButton.hidden = true;
        }
    }

    moreButton.addEventListener("click", () => load(false));

    return {
        // Change the filter (for example {category: "Homework"}) and start over.
        setParams(newParams) {
            params = newParams;
            return load(true);
        },
        reload() {
            return load(true);
        },
        // Show a just-created post at the top.
        prepend(post) {
            clearEmpty();
            listElement.prepend(createPostCard(post));
        }
    };
}
