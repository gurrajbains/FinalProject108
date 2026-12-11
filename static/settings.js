// Settings page: profile, account (username/email), password, data export, and account deletion.

// Show a success or error line under a form.
function setStatus(form, message, isError) {
    const status = form.querySelector(".form-status");
    status.textContent = message;
    status.className = "form-status " + (isError ? "error" : "success");
    status.hidden = !message;
}

// Run a form's save action with the button disabled and the result shown under the form.
function handleForm(form, action) {
    form.addEventListener("submit", async function(event) {
        event.preventDefault();

        const button = form.querySelector("button[type='submit']");
        button.disabled = true;
        setStatus(form, "", false);

        try {
            await action();
            setStatus(form, form.dataset.message || "Done.", false);
        } catch (error) {
            setStatus(form, error.message, true);
        }
        button.disabled = false;
    });
}

function sendJson(url, method, body) {
    return api(url, {method, headers: JSON_HEADERS, body: JSON.stringify(body)});
}

function updateHeaderName(name) {
    const welcome = document.getElementById("welcome");
    if (welcome) welcome.textContent = "Welcome, " + name + "!";
}

const accountForm = document.getElementById("accountForm");
const passwordForm = document.getElementById("passwordForm");

handleForm(document.getElementById("profileForm"), async function() {
    const data = await sendJson("/api/me/profile", "PATCH", {
        displayName: document.getElementById("displayName").value,
        bio: document.getElementById("bio").value
    });
    updateHeaderName(data.name);
});

handleForm(accountForm, async function() {
    const data = await sendJson("/api/me/account", "PATCH", {
        username: document.getElementById("username").value,
        email: document.getElementById("email").value,
        currentPassword: document.getElementById("accountPassword").value
    });
    document.getElementById("username").value = data.username;
    document.getElementById("email").value = data.email;
    document.getElementById("accountPassword").value = "";
    updateHeaderName(data.name);
});

handleForm(passwordForm, async function() {
    const newPassword = document.getElementById("newPassword").value;
    if (newPassword !== document.getElementById("confirmPassword").value) {
        throw new Error("The new passwords don't match");
    }
    await sendJson("/api/me/password", "POST", {
        currentPassword: document.getElementById("currentPassword").value,
        newPassword
    });
    passwordForm.reset();
});

document.getElementById("exportButton").addEventListener("click", async function() {
    const status = document.getElementById("exportStatus");
    status.hidden = true;
    try {
        const data = await api("/api/me/export");
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}));
        link.download = "my-data.json";
        link.click();
        URL.revokeObjectURL(link.href);
    } catch (error) {
        status.textContent = error.message;
        status.className = "form-status error";
        status.hidden = false;
    }
});

document.getElementById("deleteForm").addEventListener("submit", async function(event) {
    event.preventDefault();
    const form = event.currentTarget;

    if (!confirm("Delete your account permanently? This cannot be undone.")) return;

    setStatus(form, "", false);
    try {
        await sendJson("/api/me", "DELETE", {password: document.getElementById("deletePassword").value});
        window.location.href = "/";
    } catch (error) {
        setStatus(form, error.message, true);
    }
});

async function init() {
    try {
        const me = await api("/api/me");
        const profile = await api("/api/users/" + encodeURIComponent(me.username));
        document.getElementById("displayName").value = profile.displayName;
        document.getElementById("bio").value = profile.bio;
        document.getElementById("username").value = me.username;
        document.getElementById("email").value = me.email;
    } catch (error) {
        setStatus(document.getElementById("profileForm"), "Unable to load your settings: " + error.message, true);
    }
}

init();
