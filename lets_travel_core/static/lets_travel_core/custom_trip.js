/* Progressive-enhancement controller for the 6-step Custom Trip Builder (CSP-safe) */
(function () {
  "use strict";

  const card = document.getElementById("customTripCard");
  const form = document.getElementById("customTripForm");
  if (!card || !form) return;

  const panels = Array.from(form.querySelectorAll("[data-wizard-step]"));
  const stepButtons = Array.from(card.querySelectorAll("[data-step-jump]"));
  const progressFill = document.getElementById("wizardProgressFill");
  const backBtn = document.getElementById("wizardBack");
  const nextBtn = document.getElementById("wizardNext");
  const submitBtn = document.getElementById("wizardSubmit");
  const errorBox = document.getElementById("wizardStepError");
  const summaryBox = document.getElementById("wizardSummary");
  const currencyInput = document.getElementById("id_budget_currency");

  if (!panels.length) return;

  card.classList.add("js-enhanced");
  const totalSteps = panels.length;
  let currentStep = Math.max(1, Math.min(totalSteps, Number(card.dataset.initialStep || 1)));

  const showError = (msg) => {
    if (!errorBox) return;
    if (msg) {
      errorBox.textContent = msg;
      errorBox.classList.add("is-visible");
    } else {
      errorBox.textContent = "";
      errorBox.classList.remove("is-visible");
    }
  };

  const validateStep = (stepNum) => {
    showError("");
    if (stepNum === 1) {
      const checked = form.querySelectorAll('input[name="destinations"]:checked').length;
      const details = (form.querySelector("#id_destination_details")?.value || "").trim();
      if (!checked && !details) {
        showError("Please choose at least one destination or describe where you would like to go.");
        return false;
      }
    }
    if (stepNum === 2) {
      const start = form.querySelector("#id_travel_start_date")?.value || "";
      const end = form.querySelector("#id_travel_end_date")?.value || "";
      const flex = form.querySelector("#id_date_flexibility")?.value || "";
      if (flex === "fixed_dates" && !start) {
        showError("Please enter your travel dates when dates are fixed.");
        return false;
      }
      if ((start && !end) || (!start && end)) {
        showError("Please enter both start and end dates, or leave both blank.");
        return false;
      }
      if (start && end && end < start) {
        showError("Return date must be on or after your start date.");
        return false;
      }
    }
    if (stepNum === 3) {
      const adults = Number(form.querySelector("#id_number_of_adults")?.value || 0);
      if (adults < 1) {
        showError("Please include at least 1 adult traveller.");
        return false;
      }
    }
    if (stepNum === 5) {
      const amount = (form.querySelector("#id_budget_amount")?.value || "").trim();
      const currency = (currencyInput?.value || "").trim().toUpperCase();
      if (amount && !currency) {
        showError("Please enter a 3-letter currency code (for example PKR or USD) for your budget.");
        return false;
      }
      if (!amount && currency) {
        showError("Please enter a budget amount or clear the currency field.");
        return false;
      }
      if (currency && !/^[A-Z]{3}$/.test(currency)) {
        showError("Currency must be a 3-letter code such as PKR, USD, AED, or SAR.");
        return false;
      }
    }
    return true;
  };

  const updateSummary = () => {
    if (!summaryBox) return;
    const destNames = Array.from(form.querySelectorAll('input[name="destinations"]:checked'))
      .map((el) => el.dataset.label)
      .filter(Boolean);
    const customDest = (form.querySelector("#id_destination_details")?.value || "").trim();
    if (customDest) destNames.push(customDest);
    const adults = form.querySelector("#id_number_of_adults")?.value || "1";
    const children = Number(form.querySelector("#id_number_of_children")?.value || 0);
    const styleEl = form.querySelector('input[name="travel_style"]:checked');
    const styleLabel = styleEl ? styleEl.dataset.label : "Flexible";
    const budget = (form.querySelector("#id_budget_amount")?.value || "").trim();
    const curr = (currencyInput?.value || "").trim().toUpperCase();

    const parts = [
      `<strong>Summary:</strong> ${destNames.length ? destNames.join(", ") : "Destination not set yet"}`,
      `${adults} adult${adults === "1" ? "" : "s"}${children > 0 ? `, ${children} child${children === 1 ? "" : "ren"}` : ""}`,
      styleLabel,
    ];
    if (budget && curr) parts.push(`${curr} ${budget}`);
    summaryBox.innerHTML = parts.join(" &middot; ");
  };

  const renderStep = (focusHeading = false) => {
    panels.forEach((panel) => {
      const n = Number(panel.dataset.wizardStep);
      panel.classList.toggle("is-current", n === currentStep);
    });
    stepButtons.forEach((btn) => {
      const n = Number(btn.dataset.stepJump);
      btn.classList.toggle("is-active", n === currentStep);
      btn.classList.toggle("is-done", n < currentStep);
      btn.setAttribute("aria-current", n === currentStep ? "step" : "false");
    });
    if (progressFill) {
      progressFill.style.width = `${(currentStep / totalSteps) * 100}%`;
    }
    if (backBtn) backBtn.style.visibility = currentStep > 1 ? "visible" : "hidden";
    if (nextBtn) nextBtn.style.display = currentStep < totalSteps ? "inline-flex" : "none";
    if (submitBtn) submitBtn.style.display = currentStep === totalSteps ? "inline-flex" : "none";
    updateSummary();

    if (focusHeading) {
      const currentPanel = panels.find((p) => Number(p.dataset.wizardStep) === currentStep);
      const legend = currentPanel?.querySelector("legend");
      if (legend) {
        legend.setAttribute("tabindex", "-1");
        legend.focus({ preventScroll: true });
      }
      card.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  if (nextBtn) {
    nextBtn.addEventListener("click", () => {
      if (!validateStep(currentStep)) return;
      if (currentStep < totalSteps) {
        currentStep += 1;
        renderStep(true);
      }
    });
  }

  if (backBtn) {
    backBtn.addEventListener("click", () => {
      showError("");
      if (currentStep > 1) {
        currentStep -= 1;
        renderStep(true);
      }
    });
  }

  stepButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = Number(btn.dataset.stepJump);
      if (target > currentStep && !validateStep(currentStep)) return;
      currentStep = target;
      renderStep(true);
    });
  });

  // Currency preset chips
  const chips = Array.from(form.querySelectorAll("[data-currency-preset]"));
  const syncChips = () => {
    const val = (currencyInput?.value || "").trim().toUpperCase();
    chips.forEach((chip) => {
      chip.classList.toggle("is-active", chip.dataset.currencyPreset === val);
    });
  };
  chips.forEach((chip) => {
    chip.addEventListener("click", () => {
      if (!currencyInput) return;
      currencyInput.value = chip.dataset.currencyPreset;
      syncChips();
    });
  });
  if (currencyInput) {
    currencyInput.addEventListener("input", () => {
      currencyInput.value = currencyInput.value.toUpperCase();
      syncChips();
    });
    syncChips();
  }

  renderStep(false);
})();
