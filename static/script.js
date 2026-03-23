const form = document.getElementById("proposal-form");
const outputPlaceholder = document.getElementById("output-placeholder");
const outputContent = document.getElementById("output-content");
const spinner = document.getElementById("spinner");
const errorMsg = document.getElementById("error-msg");
const proposalTitle = document.getElementById("proposal-title");
const proposalSections = document.getElementById("proposal-sections");
const actionItemsSection = document.getElementById("action-items-section");
const actionItemsList = document.getElementById("action-items-list");
const expertFeedbackSection = document.getElementById("expert-feedback-section");
const expertFeedbackList = document.getElementById("expert-feedback-list");
const btnCopy = document.getElementById("btn-copy");
const btnCopyMarkdown = document.getElementById("btn-copy-markdown");
const btnRegenerate = document.getElementById("btn-regenerate");
const btnSubmit = document.getElementById("btn-submit");

let lastFormData = null;

// ---------------------------------------------------------------------------
// File drop zone setup
// ---------------------------------------------------------------------------

document.querySelectorAll(".file-drop").forEach((dropZone) => {
    const input = dropZone.querySelector(".file-input");
    const content = dropZone.querySelector(".file-drop-content");
    const selected = dropZone.querySelector(".file-selected");
    const removeBtn = dropZone.querySelector(".file-remove");
    const isMulti = input.hasAttribute("multiple");

    // Drag events
    ["dragenter", "dragover"].forEach((evt) => {
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.add("dragover");
        });
    });

    ["dragleave", "drop"].forEach((evt) => {
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.remove("dragover");
        });
    });

    dropZone.addEventListener("drop", (e) => {
        const files = e.dataTransfer.files;
        if (files.length) {
            input.files = files;
            showSelected(dropZone, input);
        }
    });

    // File selected via input
    input.addEventListener("change", () => {
        showSelected(dropZone, input);
    });

    // Remove button
    removeBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        input.value = "";
        content.style.display = "";
        selected.style.display = "none";
        input.style.pointerEvents = "";
    });
});

function showSelected(dropZone, input) {
    const content = dropZone.querySelector(".file-drop-content");
    const selected = dropZone.querySelector(".file-selected");
    const isMulti = input.hasAttribute("multiple");

    if (!input.files || !input.files.length) return;

    content.style.display = "none";
    selected.style.display = "flex";
    // Hide the file input clickability so remove button works
    input.style.pointerEvents = "none";

    if (isMulti) {
        const list = selected.querySelector(".multi-file-list");
        list.innerHTML = "";
        for (const file of input.files) {
            const item = document.createElement("div");
            item.className = "multi-file-item";
            item.innerHTML = `
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                </svg>
                <span>${file.name}</span>
            `;
            list.appendChild(item);
        }
    } else {
        selected.querySelector(".file-name").textContent = input.files[0].name;
    }
}

// ---------------------------------------------------------------------------
// Form submission
// ---------------------------------------------------------------------------

form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await generate();
});

btnRegenerate.addEventListener("click", async () => {
    if (lastFormData) await generate(lastFormData);
});

async function generate(existingFormData = null) {
    const formData = existingFormData || new FormData(form);
    lastFormData = formData;

    // Check RFP is provided
    const rfpInput = document.getElementById("rfp");
    if (!existingFormData && (!rfpInput.files || !rfpInput.files.length)) {
        showError("Please upload an RFP document.");
        return;
    }

    // UI: show loading
    outputPlaceholder.style.display = "none";
    outputContent.classList.remove("visible");
    errorMsg.classList.remove("visible");
    spinner.classList.add("visible");
    btnSubmit.disabled = true;

    try {
        const res = await fetch("/generate", {
            method: "POST",
            body: formData,
        });
        const data = await res.json();

        if (!res.ok) {
            throw new Error(data.error || "Something went wrong");
        }

        renderProposal(data);
    } catch (err) {
        showError(err.message);
        outputPlaceholder.style.display = "flex";
    } finally {
        spinner.classList.remove("visible");
        btnSubmit.disabled = false;
    }
}

function showError(msg) {
    errorMsg.textContent = msg;
    errorMsg.classList.add("visible");
}

// ---------------------------------------------------------------------------
// Render proposal
// ---------------------------------------------------------------------------

function renderProposal(data) {
    // Title
    proposalTitle.textContent = data.title || "Generated Proposal";

    // Sections
    proposalSections.innerHTML = "";
    if (data.sections && data.sections.length) {
        for (const section of data.sections) {
            const div = document.createElement("div");
            div.className = "proposal-section";

            const heading = document.createElement("div");
            heading.className = "section-heading";
            heading.textContent = section.heading;

            const content = document.createElement("div");
            content.className = "section-content";
            content.innerHTML = markdownToHtml(section.content);

            div.appendChild(heading);
            div.appendChild(content);
            proposalSections.appendChild(div);
        }
    }

    // Action items
    if (data.action_items && data.action_items.length) {
        actionItemsList.innerHTML = "";
        for (const item of data.action_items) {
            const li = document.createElement("li");
            li.textContent = item;
            actionItemsList.appendChild(li);
        }
        actionItemsSection.style.display = "block";
    } else {
        actionItemsSection.style.display = "none";
    }

    // Expert feedback
    if (data.expert_feedback && data.expert_feedback.length) {
        expertFeedbackList.innerHTML = "";
        for (const item of data.expert_feedback) {
            const div = document.createElement("div");
            const cat = (item.category || "").toLowerCase();
            let cssClass = "feedback-item";
            if (cat.includes("strength")) cssClass += " strength";
            else if (cat.includes("addition")) cssClass += " addition";
            else if (cat.includes("gap") || cat.includes("risk")) cssClass += " risk";
            else if (cat.includes("tip") || cat.includes("position")) cssClass += " tip";
            div.className = cssClass;

            const catLabel = document.createElement("div");
            catLabel.className = "feedback-category";
            catLabel.textContent = item.category;

            const text = document.createElement("div");
            text.className = "feedback-text";
            text.textContent = item.feedback;

            div.appendChild(catLabel);
            div.appendChild(text);
            expertFeedbackList.appendChild(div);
        }
        expertFeedbackSection.style.display = "block";
    } else {
        expertFeedbackSection.style.display = "none";
    }

    outputContent.classList.add("visible");
}

// Simple markdown-to-HTML (handles bold, lists, paragraphs)
function markdownToHtml(md) {
    if (!md) return "";
    let html = md
        // Bold
        .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
        // Italic
        .replace(/\*(.*?)\*/g, "<em>$1</em>")
        // Headers within sections
        .replace(/^####\s+(.+)$/gm, "<h4>$1</h4>")
        .replace(/^###\s+(.+)$/gm, "<h4>$1</h4>")
        // Unordered list items
        .replace(/^[-*]\s+(.+)$/gm, "<li>$1</li>")
        // Numbered list items
        .replace(/^\d+\.\s+(.+)$/gm, "<li>$1</li>");

    // Wrap consecutive <li> in <ul>
    html = html.replace(/((?:<li>.*<\/li>\n?)+)/g, "<ul>$1</ul>");

    // Paragraphs - split on double newlines
    html = html
        .split(/\n{2,}/)
        .map((block) => {
            block = block.trim();
            if (!block) return "";
            if (block.startsWith("<")) return block;
            return `<p>${block}</p>`;
        })
        .join("\n");

    // Clean up stray single newlines within paragraphs
    html = html.replace(/(?<!>)\n(?!<)/g, "<br>");

    return html;
}

// ---------------------------------------------------------------------------
// Copy buttons
// ---------------------------------------------------------------------------

btnCopy.addEventListener("click", () => {
    const text = getProposalAsText();
    copyToClipboard(text, btnCopy);
});

btnCopyMarkdown.addEventListener("click", () => {
    const md = getProposalAsMarkdown();
    copyToClipboard(md, btnCopyMarkdown);
});

function getProposalAsText() {
    const title = proposalTitle.textContent;
    let text = title + "\n" + "=".repeat(title.length) + "\n\n";

    document.querySelectorAll(".proposal-section").forEach((section) => {
        const heading = section.querySelector(".section-heading").textContent;
        const content = section.querySelector(".section-content").innerText;
        text += heading.toUpperCase() + "\n" + "-".repeat(heading.length) + "\n" + content + "\n\n";
    });

    const actionItems = document.querySelectorAll("#action-items-list li");
    if (actionItems.length) {
        text += "ACTION ITEMS\n------------\n";
        actionItems.forEach((li) => {
            text += "- " + li.textContent + "\n";
        });
    }

    return text.trim();
}

function getProposalAsMarkdown() {
    const title = proposalTitle.textContent;
    let md = `# ${title}\n\n`;

    document.querySelectorAll(".proposal-section").forEach((section) => {
        const heading = section.querySelector(".section-heading").textContent;
        const content = section.querySelector(".section-content").innerText;
        md += `## ${heading}\n\n${content}\n\n`;
    });

    const actionItems = document.querySelectorAll("#action-items-list li");
    if (actionItems.length) {
        md += "## Action Items\n\n";
        actionItems.forEach((li) => {
            md += `- ${li.textContent}\n`;
        });
    }

    return md.trim();
}

function copyToClipboard(text, btn) {
    navigator.clipboard.writeText(text).then(() => {
        const orig = btn.textContent;
        btn.textContent = "Copied!";
        btn.classList.add("copied");
        setTimeout(() => {
            btn.textContent = orig;
            btn.classList.remove("copied");
        }, 2000);
    });
}
