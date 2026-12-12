const username = window.PROFILE_USERNAME;
const editForm = document.getElementById("editForm");
const editError = document.getElementById("editError");
const actions = document.getElementById("profileActions");
let profile = null;



function showProfile(data){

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

    // Updates the following statistics and displays the connection lists.
    updateFollowStats(data);
    document.getElementById("profileConnections").hidden = false;

    document.getElementById("postsHeading").textContent =
        data.isMe ? "Your posts" : "Posts by " + data.name;

    actions.replaceChildren();

    // Users can edit their own profile.
    if (data.isMe){
        const edit = el("button", "", "Edit profile");
        edit.type = "button";
        edit.addEventListener("click", openEditor);
        actions.appendChild(edit);
    }else{

        // Allows users to follow or unfollow other accounts.
        const followButton = el(
            "button",
            "follow-button",
            data.is_following ? "Unfollow" : "Follow"
        );

        followButton.type = "button";

        followButton.addEventListener("click", () => toggleFollow(followButton));

        actions.appendChild(followButton);
    }
}

function openEditor(){
    document.getElementById("editName").value = profile.displayName;
    document.getElementById("editBio").value = profile.bio;
    editError.hidden = true;
    editForm.hidden = false;
    actions.hidden = true;
}

function closeEditor(){
    editForm.hidden = true;
    actions.hidden = false;
}

document.getElementById("cancelEdit").addEventListener("click", closeEditor);

editForm.addEventListener("submit", async function(event){
    event.preventDefault();

    const button = editForm.querySelector("button[type='submit']");
    button.disabled = true;
    editError.hidden = true;

    try {
        await api("/api/me/profile",{
            method: "PATCH",
            headers: JSON_HEADERS,
            body: JSON.stringify({
                displayName: document.getElementById("editName").value,
                bio: document.getElementById("editBio").value
            })
        });
        window.location.reload();     // reload so the header greeting shows the new name too
    } catch (error){
        editError.textContent = error.message;
        editError.hidden = false;
        button.disabled = false;
    }
});

async function init(){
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
// Updates the follower counts and current following status.
function updateFollowStats(data){

    Object.assign(profile, data);

    document.getElementById("statFollowers").textContent =
        data.followers_count;

    document.getElementById("statFollowing").textContent =
        data.following_count;
}


// Follows or unfollows the account currently being viewed.
async function toggleFollow(button){

    const errorMessage = document.getElementById("followError");

    button.disabled = true;
    errorMessage.hidden = true;

    try{

        // Determines whether to follow or unfollow based on the current status.
        const data = await api(`/api/users/${profile.id}/follow`, {
            method: profile.is_following ? "DELETE" : "POST"
        });

        // Updates the follower count without reloading the page.
        updateFollowStats(data);

        button.textContent = data.is_following
            ? "Unfollow"
            : "Follow";

        // Updates the followers list if it is currently open.
        if (document.getElementById("followersDetails").open) {
            await loadConnections("followers");
        }

    } catch (error){

        errorMessage.textContent = error.message;
        errorMessage.hidden = false;

    } finally {

        button.disabled = false;

    }
}


// Prevents older requests from overwriting newer results
const connectionRequests ={
    followers: 0,
    following: 0
};


// Retrieves the followers or following list of the current profile
async function loadConnections(kind){

    if (!profile) return;

    const list = document.getElementById(`${kind}List`);
    const version = ++connectionRequests[kind];

    list.replaceChildren(el("li", "", "Loading..."));

    try{

        const users = await api(
            `/api/users/${profile.id}/connections/${kind}`
        );

        if (version !== connectionRequests[kind]) return;

        list.replaceChildren();

        // Displays a message if there are no accounts in the list.
        if (users.length === 0){
            list.appendChild(el("li", "", "No users yet."));
            return;
        }

        // Creates a clickable profile link for each user.
        for (const user of users){

            const item = el("li");

            const link = el(
                "a",
                "",
                `${user.name} (@${user.username})`
            );

            link.href = profileUrl(user.username);

            item.appendChild(link);
            list.appendChild(item);
        }

    }catch (error){

        if (version !== connectionRequests[kind]) return;

        list.replaceChildren(
            el("li", "error", error.message)
        );
    }
}


// Only retrieves the connection lists when the user opens them.
// Avoids making unnecessary requests when loading the profile.
for (const kind of ["followers", "following"]){

    const details = document.getElementById(`${kind}Details`);

    details.addEventListener("toggle", () => {

        if (details.open) {
            loadConnections(kind);
        }

    });
}
init();
