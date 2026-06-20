async function fetchJson(url, options) {
    const response = await fetch(url, options);
    const contentType = response.headers.get("content-type") || "";
    const text = await response.text();
    if (contentType.includes("application/json")) {
        const data = JSON.parse(text || "{}");
        if (!response.ok) {
            throw new Error(data.error || data.message || "Server error");
        }
        return data;
    }
    if (!response.ok) {
        throw new Error(text || `HTTP ${response.status}`);
    }
    throw new Error("Invalid JSON response from server.");
}

async function uploadDocument() {
    const fileInput = document.getElementById("fileInput");
    const file = fileInput.files[0];
    const status = document.getElementById("uploadStatus");
    status.textContent = "Uploading...";

    if (!file) {
        status.textContent = "Please choose a PDF or text file.";
        return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
        const data = await fetchJson("/upload", {
            method: "POST",
            body: formData,
        });
        status.textContent = `Uploaded ${data.document.name} (${data.document.page_count} pages, ${data.document.chunks} chunks)`;
        fileInput.value = "";
        loadDocuments();
    } catch (error) {
        status.textContent = "Upload error: " + error.message;
    }
}

async function loadDocuments() {
    const docContainer = document.getElementById("documents");
    docContainer.innerHTML = "Loading...";

    try {
        const data = await fetchJson("/documents");
        if (!data.documents || data.documents.length === 0) {
            docContainer.innerHTML = "No documents uploaded yet.";
            return;
        }
        docContainer.innerHTML = data.documents
            .map(doc => `
                <div class="document-item">
                    <strong>${doc.name}</strong> — ${doc.page_count} pages<br>
                    Uploaded: ${new Date(doc.uploaded_at).toLocaleString()}<br>
                    <button onclick="deleteDocument('${doc.id}')">Delete</button>
                </div>
            `)
            .join("");
    } catch (error) {
        docContainer.innerHTML = "Error loading documents.";
    }
}

async function deleteDocument(docId) {
    try {
        const data = await fetchJson("/delete-document", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ doc_id: docId }),
        });
        if (data.success) {
            loadDocuments();
        }
    } catch (error) {
        console.error("Delete error:", error);
    }
}

async function sendWorkflow() {
    const query = document.getElementById("queryInput").value.trim();
    const workflowType = document.getElementById("workflowType").value;
    const status = document.getElementById("workflowStatus");
    const responseContainer = document.getElementById("response");
    const sourcesContainer = document.getElementById("sources");

    responseContainer.innerHTML = "";
    sourcesContainer.innerHTML = "";
    status.textContent = "Running workflow...";

    if (!query) {
        status.textContent = "Please enter a workflow query.";
        return;
    }

    try {
        const data = await fetchJson("/workflow", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ query, workflow_type: workflowType }),
        });
        if (data.success) {
            status.textContent = "Workflow complete.";
            const answerText = data.reply || data.warning || "No answer returned.";
            const errorText = data.error ? `<div class="workflow-error">Error: ${data.error}</div>` : "";
            responseContainer.innerHTML = `<pre>${answerText}</pre>${errorText}`;

            if (data.raw_chunks) {
                sourcesContainer.innerHTML = `<h3>Raw retrieved content</h3>${data.raw_chunks.map(chunk => `
                    <div class="source-item">
                        <strong>${chunk.doc_name} | page ${chunk.page_number} | chunk ${chunk.chunk_index}</strong>
                        <p>${chunk.text}</p>
                    </div>
                `).join("")}`;
            } else if (data.sources && data.sources.length) {
                sourcesContainer.innerHTML = `<h3>Sources</h3>${data.sources.map(source => `
                    <div class="source-item">
                        <strong>${source.doc_name}</strong> page ${source.page_number}
                    </div>
                `).join("")}`;
            }
        } else {
            status.textContent = data.error || "Workflow failed.";
        }
    } catch (error) {
        status.textContent = "Workflow error: " + error.message;
    }
}

window.addEventListener("load", loadDocuments);
