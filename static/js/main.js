/* ResuMetric AI — Frontend Interactivity & Form Handling */

function getCsrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.getAttribute("content") || "" : "";
}

document.addEventListener("DOMContentLoaded", () => {
  // Mobile nav drawer
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", (e) => {
      e.stopPropagation();
      const isOpen = navLinks.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("click", (e) => {
      if (navLinks.classList.contains("open") && !navLinks.contains(e.target) && e.target !== navToggle) {
        navLinks.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && navLinks.classList.contains("open")) {
        navLinks.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Analyzer upload & submission logic
  const analyzeForm = document.getElementById("analyzeForm");
  const resumeInput = document.getElementById("resumeFile");
  const dropzone = document.getElementById("dropzone");
  const fileLabel = document.getElementById("selectedFileName");
  const roleSelect = document.getElementById("targetRole");
  const jdTextarea = document.getElementById("jobDescription");
  const jdCharCount = document.getElementById("jdCharCount");
  const loadSampleBtn = document.getElementById("loadSampleJd");
  const clearJdBtn = document.getElementById("clearJd");
  const submitBtn = document.getElementById("analyzeSubmitBtn");
  const errorBox = document.getElementById("analyzeError");
  const rolePreviewBox = document.getElementById("rolePreviewBox");

  const updateSelectedFile = (file) => {
    if (!fileLabel) return;
    if (!file) {
      fileLabel.textContent = "No file chosen yet (PDF or DOCX, max 5 MB)";
      return;
    }
    const sizeKb = (file.size / 1024).toFixed(1);
    fileLabel.innerHTML = `<strong>${escapeHtml(file.name)}</strong> <span class="muted">(${sizeKb} KB)</span>`;
  };

  if (resumeInput && dropzone) {
    resumeInput.addEventListener("change", () => {
      updateSelectedFile(resumeInput.files[0]);
      if (errorBox) errorBox.style.display = "none";
    });

    ["dragenter", "dragover"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      dropzone.addEventListener(evt, (e) => {
        e.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });

    dropzone.addEventListener("drop", (e) => {
      if (e.dataTransfer && e.dataTransfer.files.length > 0) {
        resumeInput.files = e.dataTransfer.files;
        updateSelectedFile(e.dataTransfer.files[0]);
        if (errorBox) errorBox.style.display = "none";
      }
    });
  }

  // Role metadata cache embedded in page if present
  const rolesDataEl = document.getElementById("rolesDataJson");
  let rolesMap = {};
  if (rolesDataEl) {
    try {
      const rolesList = JSON.parse(rolesDataEl.textContent || "[]");
      rolesList.forEach((r) => {
        rolesMap[r.id] = r;
      });
    } catch (_err) {
      rolesMap = {};
    }
  }

  const renderRolePreview = () => {
    if (!roleSelect || !rolePreviewBox) return;
    const role = rolesMap[roleSelect.value];
    if (!role) return;
    const chips = (role.core_skills || [])
      .slice(0, 8)
      .map((s) => `<span class="chip chip-cyan">${escapeHtml(s)}</span>`)
      .join("");
    rolePreviewBox.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.45rem;">
        <strong>${escapeHtml(role.title)}</strong>
        <span class="role-category">${escapeHtml(role.category)}</span>
      </div>
      <p class="muted" style="font-size:0.88rem;margin:0 0 0.75rem;">${escapeHtml(role.summary)}</p>
      <div class="chip-wrap">${chips}</div>
    `;
  };

  if (roleSelect) {
    renderRolePreview();
    roleSelect.addEventListener("change", renderRolePreview);
  }

  const updateJdCounter = () => {
    if (jdTextarea && jdCharCount) {
      jdCharCount.textContent = `${jdTextarea.value.length.toLocaleString()} / 20,000 chars`;
    }
  };

  if (jdTextarea) {
    updateJdCounter();
    jdTextarea.addEventListener("input", updateJdCounter);
  }

  if (loadSampleBtn && jdTextarea && roleSelect) {
    loadSampleBtn.addEventListener("click", () => {
      const role = rolesMap[roleSelect.value];
      if (role && role.sample_job_description) {
        jdTextarea.value = role.sample_job_description;
        updateJdCounter();
      }
    });
  }

  if (clearJdBtn && jdTextarea) {
    clearJdBtn.addEventListener("click", () => {
      jdTextarea.value = "";
      updateJdCounter();
    });
  }

  if (analyzeForm) {
    analyzeForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      if (errorBox) errorBox.style.display = "none";

      const file = resumeInput && resumeInput.files ? resumeInput.files[0] : null;
      if (!file) {
        showAnalyzeError("Please upload a PDF or DOCX resume file first.");
        return;
      }

      const ext = file.name.split(".").pop().toLowerCase();
      if (!["pdf", "docx"].includes(ext)) {
        showAnalyzeError("Unsupported file format. Only .pdf and .docx resumes are allowed.");
        return;
      }

      const formData = new FormData(analyzeForm);
      const originalBtnHtml = submitBtn.innerHTML;
      submitBtn.disabled = true;
      submitBtn.innerHTML = `<span class="spinner"></span> Running Local NLP Analysis...`;

      try {
        const res = await fetch("/api/analyze", {
          method: "POST",
          headers: {
            "X-CSRFToken": getCsrfToken(),
          },
          body: formData,
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          showAnalyzeError(data.error || "Analysis failed. Please verify your document and try again.");
          submitBtn.disabled = false;
          submitBtn.innerHTML = originalBtnHtml;
          return;
        }
        window.location.href = data.redirect_url || `/results/${data.analysis_id}`;
      } catch (_err) {
        showAnalyzeError("Network or server error occurred while running local analysis.");
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalBtnHtml;
      }
    });
  }

  function showAnalyzeError(msg) {
    if (!errorBox) return;
    errorBox.textContent = msg;
    errorBox.style.display = "block";
    errorBox.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // History page actions (delete single & clear all)
  document.querySelectorAll("[data-delete-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-delete-id");
      btn.disabled = true;
      try {
        const res = await fetch(`/api/history/${id}`, {
          method: "DELETE",
          headers: { "X-CSRFToken": getCsrfToken() },
        });
        const data = await res.json();
        if (res.ok && data.ok) {
          const row = btn.closest("tr");
          if (row) row.remove();
          if (document.querySelectorAll("#historyTableBody tr").length === 0) {
            window.location.reload();
          }
        } else {
          btn.disabled = false;
        }
      } catch (_err) {
        btn.disabled = false;
      }
    });
  });

  const skillsGapSwitcher = document.getElementById("skillsGapSwitcher");
  if (skillsGapSwitcher) {
    skillsGapSwitcher.addEventListener("change", () => {
      if (skillsGapSwitcher.value) {
        window.location.href = skillsGapSwitcher.value;
      }
    });
  }

  const historyRoleFilter = document.getElementById("historyRoleFilter");
  if (historyRoleFilter && historyRoleFilter.form) {
    historyRoleFilter.addEventListener("change", () => {
      historyRoleFilter.form.submit();
    });
  }

  const clearModal = document.getElementById("clearHistoryModal");
  const openClearBtn = document.getElementById("openClearHistoryBtn");
  const cancelClearBtn = document.getElementById("cancelClearHistoryBtn");
  const confirmClearBtn = document.getElementById("confirmClearHistoryBtn");

  if (clearModal && openClearBtn) {
    openClearBtn.addEventListener("click", () => clearModal.classList.add("open"));
    if (cancelClearBtn) {
      cancelClearBtn.addEventListener("click", () => clearModal.classList.remove("open"));
    }
    if (confirmClearBtn) {
      confirmClearBtn.addEventListener("click", async () => {
        confirmClearBtn.disabled = true;
        const res = await fetch("/api/history/clear", {
          method: "POST",
          headers: { "X-CSRFToken": getCsrfToken() },
        });
        if (res.ok) {
          window.location.reload();
        } else {
          confirmClearBtn.disabled = false;
        }
      });
    }
  }
});

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
