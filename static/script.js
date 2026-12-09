showWelcome(document.getElementById("welcome"));

const postForm = document.getElementById("postForm");
const feed = document.getElementById("feed");

postForm.addEventListener("submit", function(event) {
    event.preventDefault();

    const content = document.getElementById("postContent");
    const category = document.getElementById("category");

    if (!content.value.trim()) {
        return;
    }

    const post = document.createElement("article");
    post.className = "card";

    const username = document.createElement("strong");
    username.textContent = "You";

    const topic = document.createElement("small");
    topic.textContent = category.value;

    const message = document.createElement("p");
    message.textContent = content.value.trim();

    const actions = document.createElement("div");
    actions.className = "actions";

    actions.innerHTML = `
        <button type="button">Like</button>
        <button type="button">Dislike</button>
        <button type="button">Comment</button>
    `;

    post.append(username, topic, message, actions);
    feed.prepend(post);

    postForm.reset();
});
