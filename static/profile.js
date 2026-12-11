// Profile page: show a member's profile, let owners edit it, and list their posts.

const username = window.PROFILE_USERNAME;

const editForm = document.getElementById("editForm");
const editError = document.getElementById("editError");
const actions = document.getElementById("profileActions");
let profile = null;

function showProfile(data) {
    profile = data;

    document.getElementById("profileAvatar").replaceChildren(createAvatar(data, "large"));
    document.getElementById("profileName").textContent = data.name;
    document.getElementById("profileHandle").textContent = "@" + data.username;
    document.getElementById("profileBio").textContent = data.bio || (data.isMe ? "You haven't written a bio yet." : "No bio yet.");
    document.getElementById("profileJoined").textContent =
        "Joined " + new Date(data.joinedAt).toLocaleDateString([], {month: "long", year: "numeric"});
    document.getElementById("statPosts").textContent = data.post_count;
    document.getElementById("statComments").textContent = data.comment_count;
    document.getElementById("statLikes").textContent = data.likes_received;
    document.getElementById("postsHeading").textContent = data.isMe ? "Your posts" : "Posts by " + data.name;

    actions.replaceChildren();
    if (data.isMe) {
        const edit = el("button", "", "Edit profile");
        edit.type = "button";
        edit.addEventListener("click", openEditor);
        actions.appendChild(edit);
    }
}

function openEditor() {
    document.getElementById("editName").value = profile.displayName;
    document.getElementById("editBio").value = profile.bio;
    editError.hidden = true;
    editForm.hidden = false;
    actions.hidden = true;
}

function closeEditor() {
    editForm.hidden = true;
    actions.hidden = false;
}

document.getElementById("cancelEdit").addEventListener("click", closeEditor);

editForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const button = editForm.querySelector("button[type='submit']");
    button.disabled = true;
    editError.hidden = true;

    try {
        await api("/api/me/profile", {
            method: "PATCH",
            headers: JSON_HEADERS,
            body: JSON.stringify({
                displayName: document.getElementById("editName").value,
                bio: document.getElementById("editBio").value
            })
        });
        window.location.reload();     // reload so the header greeting shows the new name too
    } catch (error) {
        editError.textContent = error.message;
        editError.hidden = false;
        button.disabled = false;
    }
});

async function init() {
    try {
        showProfile(await api("/api/users/" + encodeURIComponent(username)));
    } catch (error) {
        document.getElementById("profileName").textContent = "Unable to load profile";
        document.getElementById("profileBio").textContent = error.message;
        return;
    }

    const list = new PostList(
        document.getElementById("profilePosts"),
        document.getElementById("loadMore"),
        profile.isMe ? "You haven't posted anything yet." : "No posts yet."
    );
    list.setParams({author: profile.username});
}

init();
