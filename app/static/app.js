"use strict";

// Small progressive-enhancement helpers for the paste view page.

function copyText(text, button) {
    navigator.clipboard.writeText(text).then(function () {
        const original = button.textContent;
        button.textContent = "Copied!";
        setTimeout(function () {
            button.textContent = original;
        }, 1500);
    });
}

document.addEventListener("DOMContentLoaded", function () {
    const copyBtn = document.getElementById("copy-btn");
    const code = document.getElementById("paste-code");
    if (copyBtn && code) {
        copyBtn.addEventListener("click", function () {
            copyText(code.textContent, copyBtn);
        });
    }

    const copyToken = document.getElementById("copy-token");
    const token = document.getElementById("delete-token");
    if (copyToken && token) {
        copyToken.addEventListener("click", function () {
            copyText(token.textContent, copyToken);
        });
    }

    // Render absolute expiry timestamps in the viewer's local time.
    document.querySelectorAll("[data-expires]").forEach(function (el) {
        const ts = parseInt(el.getAttribute("data-expires"), 10);
        if (!Number.isNaN(ts)) {
            const d = new Date(ts * 1000);
            el.textContent = "expires " + d.toLocaleString();
        }
    });
});
