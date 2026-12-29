/* Let's Travel & Tours — lightweight zero-dependency UI interactions */
(function () {
  "use strict";

  document.documentElement.classList.add("js");

  // 1. Sticky navbar solid-state transition on scroll
  const header = document.getElementById("siteHeader");
  if (header && !header.classList.contains("is-solid")) {
    const syncHeader = () => {
      header.classList.toggle("is-scrolled", window.scrollY > 36);
    };
    syncHeader();
    window.addEventListener("scroll", syncHeader, { passive: true });
  }

  // 2. Full-screen mobile navigation drawer
  const openBtn = document.getElementById("navToggle");
  const closeBtn = document.getElementById("drawerClose");
  const drawer = document.getElementById("mobileDrawer");
  let lastFocus = null;

  const getDrawerFocusable = () => {
    if (!drawer) return [];
    return Array.from(drawer.querySelectorAll(
      'a[href], area[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
    )).filter((element) => element.getClientRects().length > 0);
  };

  const focusDrawerStart = () => {
    if (!drawer || !drawer.classList.contains("is-open")) return;
    const target = closeBtn || getDrawerFocusable()[0] || drawer;
    target.focus({ preventScroll: true });
  };

  const setDrawer = (isOpen) => {
    if (!drawer) return;
    const wasOpen = drawer.classList.contains("is-open");
    if (wasOpen === isOpen) return;

    if (isOpen) {
      lastFocus = document.activeElement;
      drawer.classList.add("is-open");
      drawer.setAttribute("aria-hidden", "false");
      drawer.setAttribute("aria-modal", "true");
      document.body.style.overflow = "hidden";
      document.body.classList.add("drawer-open");
      if (openBtn) {
        openBtn.setAttribute("aria-expanded", "true");
        openBtn.setAttribute("aria-label", "Close navigation menu");
      }

      // Let keyboard activation finish before moving focus into the dialog.
      window.setTimeout(() => {
        if (!drawer.classList.contains("is-open")) return;
        const target = closeBtn || getDrawerFocusable()[0] || drawer;
        target.focus({ preventScroll: true });
      });
      return;
    }

    drawer.classList.remove("is-open");
    drawer.setAttribute("aria-hidden", "true");
    drawer.setAttribute("aria-modal", "false");
    document.body.style.overflow = "";
    document.body.classList.remove("drawer-open");
    if (openBtn) {
      openBtn.setAttribute("aria-expanded", "false");
      openBtn.setAttribute("aria-label", "Open navigation menu");
    }
    const restoreTarget = lastFocus;
    lastFocus = null;
    if (restoreTarget && restoreTarget.isConnected && typeof restoreTarget.focus === "function") {
      restoreTarget.focus({ preventScroll: true });
    }
  };

  if (openBtn) {
    openBtn.addEventListener("click", () => setDrawer(true));
    openBtn.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        setDrawer(true);
      } else if (event.key === " ") {
        event.preventDefault();
      }
    });
    openBtn.addEventListener("keyup", (event) => {
      if (event.key === " " && drawer && !drawer.classList.contains("is-open")) {
        setDrawer(true);
      }
      if ((event.key === "Enter" || event.key === " ") && drawer && drawer.classList.contains("is-open")) {
        window.setTimeout(focusDrawerStart, 0);
      }
    });
  }
  if (closeBtn) closeBtn.addEventListener("click", () => setDrawer(false));
  if (drawer) {
    drawer.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => setDrawer(false));
    });
  }
  document.addEventListener("keydown", (e) => {
    if (!drawer || !drawer.classList.contains("is-open")) return;
    if (e.key === "Escape") {
      e.preventDefault();
      setDrawer(false);
      return;
    }
    if (e.key === "Tab") {
      const focusable = getDrawerFocusable();
      if (!focusable.length) {
        e.preventDefault();
        drawer.focus({ preventScroll: true });
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const activeIndex = focusable.indexOf(document.activeElement);
      if (e.shiftKey && (activeIndex <= 0)) {
        e.preventDefault();
        last.focus({ preventScroll: true });
      } else if (!e.shiftKey && (activeIndex === -1 || activeIndex === focusable.length - 1)) {
        e.preventDefault();
        first.focus({ preventScroll: true });
      }
    }
  });

  // 2b. Desktop dropdown menus: keyboard and screen-reader support.
  // Hover still opens them through CSS. Enter, Space or Down toggles from the keyboard.
  document.querySelectorAll("[data-dropdown-trigger]").forEach((trigger) => {
    const item = trigger.closest(".nav-item");
    const menu = document.getElementById(trigger.getAttribute("aria-controls"));
    if (!item || !menu) return;
    const links = Array.from(menu.querySelectorAll('[role="menuitem"]'));
    let hovering = false;

    const syncExpanded = () => {
      const visible = item.classList.contains("is-open") ||
        (hovering && !item.classList.contains("is-dismissed"));
      trigger.setAttribute("aria-expanded", String(visible));
    };
    const open = () => {
      item.classList.remove("is-dismissed");
      item.classList.add("is-open");
      syncExpanded();
    };
    const close = () => {
      item.classList.remove("is-open");
      item.classList.add("is-dismissed");
      syncExpanded();
    };

    item.addEventListener("mouseenter", () => {
      hovering = true;
      item.classList.remove("is-dismissed");
      syncExpanded();
    });
    item.addEventListener("mouseleave", () => {
      hovering = false;
      syncExpanded();
    });
    item.addEventListener("focusout", (event) => {
      if (!item.contains(event.relatedTarget)) {
        item.classList.remove("is-open");
        syncExpanded();
      }
    });

    trigger.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        if (item.classList.contains("is-open")) close();
        else open();
      } else if (event.key === "ArrowDown") {
        event.preventDefault();
        open();
        if (links[0]) links[0].focus();
      }
    });

    menu.addEventListener("keydown", (event) => {
      const index = links.indexOf(document.activeElement);
      const last = links.length - 1;
      const next = {
        ArrowDown: index === last ? 0 : index + 1,
        ArrowUp: index <= 0 ? last : index - 1,
        Home: 0,
        End: last,
      }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      links[next].focus();
    });

    document.addEventListener("keydown", (event) => {
      if (event.key !== "Escape") return;
      const hadFocus = menu.contains(document.activeElement);
      if (!item.classList.contains("is-open") && !hovering) return;
      close();
      if (hadFocus) trigger.focus();
    });
  });

  // 3. Instant client-side package filters on /destinations/
  const filterRoot = document.getElementById("packageFilters");
  const cards = Array.from(document.querySelectorAll("[data-package-card]"));
  const countEl = document.getElementById("filterCount");
  const emptyEl = document.getElementById("filterEmpty");

  if (filterRoot && cards.length) {
    const state = {
      dest: "all",
      category: filterRoot.dataset.initialCategory || "all",
      price: "any",
    };

    const applyFilters = () => {
      let visible = 0;
      cards.forEach((card) => {
        const dest = (card.dataset.dest || "").toLowerCase();
        const cat = (card.dataset.category || "").toLowerCase();
        const priceRaw = card.dataset.price;
        const price = priceRaw ? Number(priceRaw) : null;

        const matchDest = state.dest === "all" || dest === state.dest;
        const matchCat = state.category === "all" || cat === state.category;
        let matchPrice = true;
        if (state.price === "under-100k") {
          matchPrice = price !== null && price < 100000;
        } else if (state.price === "100k-200k") {
          matchPrice = price !== null && price >= 100000 && price <= 200000;
        } else if (state.price === "over-200k") {
          matchPrice = price !== null && price > 200000;
        } else if (state.price === "request") {
          matchPrice = price === null;
        }

        const show = matchDest && matchCat && matchPrice;
        card.style.display = show ? "" : "none";
        if (show) visible += 1;
      });

      if (countEl) {
        countEl.textContent =
          visible === 1 ? "Showing 1 package" : `Showing ${visible} packages`;
      }
      if (emptyEl) emptyEl.style.display = visible === 0 ? "block" : "none";
    };

    filterRoot.querySelectorAll("[data-filter-group]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const group = btn.dataset.filterGroup;
        const value = (btn.dataset.filterValue || "all").toLowerCase();
        state[group] = value;

        filterRoot
          .querySelectorAll(`[data-filter-group="${group}"]`)
          .forEach((other) => other.classList.toggle("is-active", other === btn));

        applyFilters();
      });
    });

    applyFilters();
  }

  // 4. Conditional sections on Flight Enquiry form
  const tripType = document.getElementById("id_trip_type");
  const returnBox = document.getElementById("return-section");
  const returnInput = document.getElementById("id_return_date");
  const multiBox = document.getElementById("multi-city-section");
  const multiInput = document.getElementById("id_multi_city_routes");

  if (tripType) {
    const syncTripFields = () => {
      const val = tripType.value;
      if (returnBox) returnBox.classList.toggle("is-visible", val === "return");
      if (returnInput) returnInput.required = val === "return";
      if (multiBox) multiBox.classList.toggle("is-visible", val === "multi_city");
      if (multiInput) multiInput.required = val === "multi_city";
    };
    tripType.addEventListener("change", syncTripFields);
    syncTripFields();
  }

  // 5. Homepage search tabs. Without JavaScript each tab is a plain link to its form page.
  document.querySelectorAll("[data-finder]").forEach((finder) => {
    const tabs = Array.from(finder.querySelectorAll('[role="tab"]'));
    const select = (tab, moveFocus) => {
      tabs.forEach((other) => {
        const isCurrent = other === tab;
        other.setAttribute("aria-selected", String(isCurrent));
        other.tabIndex = isCurrent ? 0 : -1;
        document.getElementById(other.getAttribute("aria-controls")).hidden = !isCurrent;
      });
      if (moveFocus) tab.focus();
    };
    tabs.forEach((tab, index) => {
      tab.tabIndex = tab.getAttribute("aria-selected") === "true" ? 0 : -1;
      tab.addEventListener("click", (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        select(tab, false);
      });
      tab.addEventListener("keydown", (event) => {
        const next = {
          ArrowRight: (index + 1) % tabs.length,
          ArrowLeft: (index - 1 + tabs.length) % tabs.length,
          Home: 0,
          End: tabs.length - 1,
          " ": index,
        }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        select(tabs[next], true);
      });
    });
  });

  // 6. A return, check-out or end date can never be before the first date.
  [
    ["departure_date", "return_date"],
    ["check_in_date", "check_out_date"],
    ["travel_start_date", "travel_end_date"],
  ].forEach(([startName, endName]) => {
    document.querySelectorAll(`input[type="date"][name="${startName}"]`).forEach((start) => {
      const end = start.form && start.form.elements[endName];
      if (!end) return;
      const earliest = end.min;
      const sync = () => {
        end.min = start.value || earliest;
        if (end.value && end.value < end.min) end.value = "";
      };
      start.addEventListener("change", sync);
      if (start.value) end.min = start.value;
    });
  });

  // 7. Visa list: search, region buttons, links straight to one country, and "Apply" filling the form.
  // Without JavaScript the whole list is shown and "Apply" opens the form page with the country filled in.
  const visaItems = Array.from(document.querySelectorAll("[data-visa-item]"));
  if (visaItems.length) {
    const search = document.getElementById("visaSearch");
    const count = document.getElementById("visaCount");
    const none = document.getElementById("visaNone");
    const regionButtons = Array.from(document.querySelectorAll("[data-visa-region]"));
    const plain = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const wordsOf = (text) => plain(text).split(/[^a-z0-9]+/).filter(Boolean);
    const itemWords = new Map(visaItems.map((item) => [item, wordsOf(item.dataset.words)]));
    let region = "all";

    document.querySelectorAll("[data-visa-tools]").forEach((tool) => { tool.hidden = false; });

    const apply = () => {
      const wanted = wordsOf(search.value);
      let shown = 0;
      document.querySelectorAll("[data-visa-group]").forEach((group) => {
        let groupShown = 0;
        group.querySelectorAll("[data-visa-item]").forEach((item) => {
          const matches = (region === "all" || group.dataset.visaGroup === region) &&
            wanted.every((word) => itemWords.get(item).some((other) => other.startsWith(word)));
          item.hidden = !matches;
          if (matches) groupShown += 1;
        });
        group.hidden = groupShown === 0;
        shown += groupShown;
      });
      none.hidden = shown > 0;
      count.textContent = shown === 1 ? "1 country shown" : `${shown} countries shown`;
    };
    const setRegion = (value) => {
      region = value;
      regionButtons.forEach((button) => {
        button.setAttribute("aria-pressed", String(button.dataset.visaRegion === value));
      });
    };

    regionButtons.forEach((button) => {
      button.addEventListener("click", () => {
        setRegion(button.dataset.visaRegion);
        search.value = "";
        apply();
      });
    });
    search.addEventListener("input", () => {
      setRegion("all");
      apply();
    });
    search.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      const first = search.value.trim() && visaItems.find((item) => !item.hidden);
      if (first) {
        first.open = true;
        first.querySelector("summary").focus();
      }
    });

    const openFromAddress = () => {
      const item = visaItems.find((other) => `#${other.id}` === decodeURIComponent(window.location.hash));
      if (!item) return;
      item.open = true;
      item.scrollIntoView();
    };
    openFromAddress();
    window.addEventListener("hashchange", openFromAddress);

    document.querySelectorAll("[data-visa-apply]").forEach((link) => {
      link.addEventListener("click", (event) => {
        const field = document.getElementById("id_destination_country");
        const name = document.getElementById("id_full_name");
        if (!field || event.ctrlKey || event.metaKey || event.shiftKey) return;
        event.preventDefault();
        field.value = link.dataset.visaApply;
        const chosen = document.getElementById("visaChosen");
        if (chosen) {
          chosen.textContent = `Your enquiry is for ${link.dataset.visaApply}. Add your details below.`;
          chosen.hidden = false;
        }
        document.getElementById("visa-form").scrollIntoView();
        if (name) name.focus({ preventScroll: true });
      });
    });
  }

  // 8. Visa file checklist: the ticked and missing documents go into the WhatsApp message.
  const visaFile = document.getElementById("visaFile");
  const visaFileSend = document.getElementById("visaFileSend");
  if (visaFile && visaFileSend) {
    const boxes = Array.from(visaFile.querySelectorAll('input[type="checkbox"]'));
    const status = document.getElementById("visaFileStatus");
    const generalLink = visaFileSend.href;
    const sync = () => {
      const have = boxes.filter((box) => box.checked).map((box) => box.value);
      const missing = boxes.filter((box) => !box.checked).map((box) => box.value);
      if (!have.length) {
        visaFileSend.href = generalLink;
        status.textContent = "";
        return;
      }
      const lines = ["Assalam-o-Alaikum, I need help with a visa file.", `I have: ${have.join(", ")}.`];
      if (missing.length) lines.push(`I do not have: ${missing.join(", ")}.`);
      visaFileSend.href = `${visaFileSend.dataset.base}?text=${encodeURIComponent(lines.join("\n"))}`;
      status.textContent = `${have.length} of ${boxes.length} ticked`;
    };
    visaFile.addEventListener("change", sync);
    sync();
  }
})();
