const userSearch = document.getElementById("userSearch");
const exploreStatus = document.getElementById("exploreStatus");
const exploreResults = document.getElementById("exploreResults");

let searchTimer;
let searchVersion = 0;

// Creates an HTML element
function createElement(tag, className, content){
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (content !== undefined) element.textContent = content;
    return element;
}

// Creates a user card
function renderUser(user){
    const card = createElement("article", "card explore-user");
    const header = createElement("div", "explore-user-header");
    const info = createElement("div", "explore-user-info");

    const avatar = createElement("div", "explore-avatar", (user.name || user.username)[0].toUpperCase());
    const name = createElement("a", "explore-name", user.name || user.username);
    const username = createElement("p", "muted", "@" + user.username);
    const bio = createElement("p", "explore-bio", user.bio || "No bio yet.");
    const followers = createElement("p", "muted", `${user.followers_count} followers`);

    name.href = `/profile/${encodeURIComponent(user.username)}`;

    const followButton = createElement("button", "explore-follow", user.is_following ? "Unfollow" : "Follow");
    followButton.type = "button";

    followButton.addEventListener("click", async () => {
        await toggleFollow(user, followButton, followers);
    });

    info.append(name, username);
    header.append(avatar, info, followButton);
    card.append(header, bio, followers);

    return card;
}

// Loads matching users
async function loadUsers(){
    const version = ++searchVersion;
    const search = userSearch.value.trim();

    exploreStatus.textContent = "Loading users...";

    try {
        const users = await api(`/api/explore/users?q=${encodeURIComponent(search) }`);

        if (version !== searchVersion) return;

        exploreResults.replaceChildren();

        for (const user of users){
            exploreResults.appendChild(renderUser(user));
        }

        exploreStatus.textContent = users.length ? `${users.length} users found` : "No users found.";

    } catch (error){
        if (version === searchVersion) exploreStatus.textContent = error.message || "Unable to load users.";
    }
}

// Follows or unfollows a user
async function toggleFollow(user, followButton, followers){
    if (followButton.disabled) return;

    followButton.disabled = true;

    try{
        const data = await api(`/api/users/${user.id}/follow`,{
            method: user.is_following ? "DELETE" : "POST"
        });

        user.is_following = data.is_following;
        user.followers_count = data.followers_count;

        followButton.textContent = user.is_following ? "Unfollow" : "Follow";
        followers.textContent = `${user.followers_count} followers`;

        // Refresh results if the original card was replaced during the request
        if (!followButton.isConnected) await loadUsers();

    }catch (error){
        exploreStatus.textContent = error.message || "Unable to update following status.";
    }finally{
        followButton.disabled = false;
    }
}

// Search while the user types
userSearch.addEventListener("input", () =>{
    clearTimeout(searchTimer);
    searchVersion++;
    exploreResults.replaceChildren();
    exploreStatus.textContent = "Searching...";
    searchTimer = setTimeout(loadUsers, 300);
});

// Load community members when the page opens
loadUsers();