const loginTab = document.getElementById("loginTab");
const registerTab = document.getElementById("registerTab");

const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");

const message = document.getElementById("message");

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

loginForm.addEventListener("submit", function(event) {
    event.preventDefault();

    loginForm.reset();

    message.textContent =
        "Login is not connected yet. Use the demo feed link below.";
});

registerForm.addEventListener("submit", function(event) {
    event.preventDefault();

    const password =
        document.getElementById("registerPassword").value;

    const confirmation =
        document.getElementById("confirmPassword").value;

    if (password !== confirmation) {
        message.textContent = "Passwords do not match.";
        return;
    }

    registerForm.reset();

    message.textContent =
        "Registration preview complete. No account was created.";
});
