const loginTab = document.getElementById("loginTab");
const registerTab = document.getElementById("registerTab");

const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");

const message = document.getElementById("message");

function setMessage(text, isError = false) {
    message.textContent = text;
    message.className = isError ? "error" : "";
}

function switchForm(register) {
    loginForm.hidden = register;
    registerForm.hidden = !register;

    loginTab.classList.toggle("active", !register);
    registerTab.classList.toggle("active", register);

    message.textContent = "";
}

loginTab.addEventListener("click", function() {
    switchForm(false);
});

registerTab.addEventListener("click", function() {
    switchForm(true);
});

async function submitAuth(form, url, payload, busyText) {
    const button = form.querySelector("button[type='submit']");
    button.disabled = true;
    setMessage(busyText);

    try {
        await api(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        window.location.href = "/feed";

        return true;
    } catch (error) {
        setMessage(error.message, true);
        button.disabled = false;
        return false;
    } 
}

loginForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const passwordInput = document.getElementById("loginPassword");

    const ok = await submitAuth(loginForm, "/api/login", {
        username: document.getElementById("loginUsername").value.trim(),
        password: passwordInput.value
    }, "Logging in...");

    if (!ok) {
        passwordInput.value = "";
    }
});

registerForm.addEventListener("submit", async function(event) {
    event.preventDefault();

    const password =
        document.getElementById("registerPassword").value;

    const confirmation =
        document.getElementById("confirmPassword").value;

    if (password !== confirmation) {
        message.textContent = "Passwords do not match.";
        return;
    }

    if (new TextEncoder().encode(password).length > 72) {
        message.textContent = "Password too long. Must be 72 characters or less.";
        return;
    }

    const ok = await submitAuth(registerForm, "/api/register", {
        username: document.getElementById("registerUsername").value.trim(),
        email: document.getElementById("registerEmail").value.trim(),
        password: password
    }, "Creating your account...");
});
