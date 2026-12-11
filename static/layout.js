// Helpers shared by every page after login (loaded after common.js).

const JSON_HEADERS = {"Content-Type": "application/json"};

// Build an element with an optional class and text (text is never treated as HTML).
function el(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

// A round avatar with the user's first letter, colored from their username.
function createAvatar(user, size) {
    const name = user.name || user.username;
    const avatar = el("span", "avatar" + (size ? " " + size : ""), name.trim().charAt(0).toUpperCase() || "?");

    let hue = 0;
    for (const letter of user.username) hue = (hue * 31 + letter.charCodeAt(0)) % 360;
    avatar.style.backgroundColor = `hsl(${hue}, 55%, 45%)`;

    return avatar;
}

function profileUrl(username) {
    return "/profile/" + encodeURIComponent(username);
}

// "just now", "5 min ago", "3 hr ago", or a date.
function formatTime(iso) {
    const date = new Date(iso);
    const seconds = Math.floor((Date.now() - date.getTime()) / 1000);

    if (seconds < 60) return "just now";
    if (seconds < 3600) return Math.floor(seconds / 60) + " min ago";
    if (seconds < 86400) return Math.floor(seconds / 3600) + " hr ago";

    return date.toLocaleDateString([], {month: "short", day: "numeric", year: "numeric"});
}

// "3:45 PM" for chat bubbles.
function formatClock(iso) {
    return new Date(iso).toLocaleTimeString([], {hour: "numeric", minute: "2-digit"});
}
