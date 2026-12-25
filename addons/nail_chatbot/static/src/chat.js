/** @odoo-module **/
import { rpc } from "@web/core/network/rpc";

const history = [];

function add(box, text, who) {
    const log = box.querySelector(".nail-chat-log");
    const bubble = document.createElement("div");
    bubble.className = `nail-chat-msg ${who}`;
    bubble.textContent = text; // never HTML: the text comes from the visitor and the AI
    log.appendChild(bubble);
    log.scrollTop = log.scrollHeight;
    return bubble;
}

document.addEventListener("click", (ev) => {
    if (ev.target.closest(".nail-chat-toggle, .nail-chat-close")) {
        const box = ev.target.closest(".nail-chat");
        const panel = box.querySelector(".nail-chat-panel");
        panel.classList.toggle("d-none");
        if (!panel.classList.contains("d-none")) {
            box.querySelector("input").focus();
        }
    }
});

document.addEventListener("submit", async (ev) => {
    const form = ev.target.closest(".nail-chat-form");
    if (!form) {
        return;
    }
    ev.preventDefault();
    const box = form.closest(".nail-chat");
    const input = form.querySelector("input");
    const send = form.querySelector("button");
    const message = input.value.trim();
    if (!message || send.disabled) {
        return;
    }
    input.value = "";
    send.disabled = true;
    add(box, message, "user");
    const waiting = add(box, "Đang trả lời…", "bot");
    try {
        const { answer } = await rpc("/nail-chat", { message, history });
        waiting.textContent = answer;
        history.push({ role: "user", content: message }, { role: "assistant", content: answer });
        history.splice(0, history.length - 6);
    } catch {
        waiting.textContent = "Không gửi được, bạn thử lại hoặc gọi tiệm nhé.";
    } finally {
        send.disabled = false;
    }
});
