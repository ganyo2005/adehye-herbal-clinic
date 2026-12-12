/* Adehye Herbal Clinic – small progressive enhancements.
   Every page still works without JavaScript; this just makes it smoother. */
(function () {
  "use strict";

  // Navbar shadow on scroll
  var nav = document.querySelector(".site-nav");
  if (nav) {
    var onScroll = function () { nav.classList.toggle("scrolled", window.scrollY > 8); };
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // Fade-in sections as they scroll into view
  var reveals = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
      });
    }, { threshold: 0.12 });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("in"); });
  }

  // Quantity steppers: [data-qty] wraps  - input +
  document.querySelectorAll("[data-qty]").forEach(function (wrap) {
    var input = wrap.querySelector("input");
    var min = parseInt(input.min || "1", 10);
    var max = parseInt(input.max || "999", 10);
    var autoSubmit = wrap.hasAttribute("data-autosubmit");
    var update = function (val) {
      val = Math.max(min, Math.min(max, val || min));
      input.value = val;
      wrap.querySelector("[data-dec]").disabled = val <= min;
      wrap.querySelector("[data-inc]").disabled = val >= max;
    };
    wrap.querySelector("[data-dec]").addEventListener("click", function () {
      update(parseInt(input.value, 10) - 1);
      if (autoSubmit) input.form.submit();
    });
    wrap.querySelector("[data-inc]").addEventListener("click", function () {
      update(parseInt(input.value, 10) + 1);
      if (autoSubmit) input.form.submit();
    });
    input.addEventListener("change", function () {
      update(parseInt(input.value, 10));
      if (autoSubmit) input.form.submit();
    });
    update(parseInt(input.value, 10));
  });

  // Product gallery thumbnails
  var mainImg = document.getElementById("galleryMain");
  document.querySelectorAll("[data-gallery-src]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      mainImg.src = btn.getAttribute("data-gallery-src");
      mainImg.alt = btn.getAttribute("data-gallery-alt") || mainImg.alt;
      document.querySelectorAll("[data-gallery-src]").forEach(function (b) { b.classList.remove("active"); });
      btn.classList.add("active");
    });
  });

  // Checkout: show address fields only for delivery
  var deliveryRadios = document.querySelectorAll("input[name='delivery_method']");
  var addressBlock = document.getElementById("addressFields");
  var feeRow = document.getElementById("deliveryFeeRow");
  if (deliveryRadios.length && addressBlock) {
    var syncDelivery = function () {
      var checked = document.querySelector("input[name='delivery_method']:checked");
      var isDelivery = !checked || checked.value === "delivery";
      addressBlock.hidden = !isDelivery;
      if (feeRow) {
        feeRow.hidden = !isDelivery;
        var totalEl = document.getElementById("orderTotal");
        if (totalEl) totalEl.textContent = isDelivery ? totalEl.dataset.withDelivery : totalEl.dataset.withoutDelivery;
      }
      var onDelivery = document.querySelector("input[name='payment_method'][value='pay_on_delivery']");
      if (onDelivery) {
        onDelivery.disabled = !isDelivery;
        onDelivery.closest(".choice-card").style.opacity = isDelivery ? "1" : ".5";
        if (!isDelivery && onDelivery.checked) {
          var clinic = document.querySelector("input[name='payment_method'][value='pay_at_clinic']");
          if (clinic) clinic.checked = true;
        }
      }
    };
    deliveryRadios.forEach(function (r) { r.addEventListener("change", syncDelivery); });
    syncDelivery();
  }

  // Prevent double submission of important forms
  document.querySelectorAll("form[data-once]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var btn = form.querySelector("[type=submit]");
      if (btn) {
        setTimeout(function () { btn.disabled = true; btn.innerHTML = '<span class="spinner-border spinner-border-sm"></span> Please wait…'; }, 0);
      }
    });
  });

  // Appointment booking: date chips + live time slots
  var booking = document.getElementById("bookingForm");
  if (booking) {
    var dateInput = booking.querySelector("input[name='appointment_date']");
    var slotSelect = booking.querySelector("select[name='time_slot']");
    var slotGrid = document.getElementById("slotGrid");
    var slotMsg = document.getElementById("slotMessage");
    var slotsUrl = booking.getAttribute("data-slots-url");
    var initialSlot = slotSelect.value;

    var renderSlots = function (slots, message) {
      slotSelect.innerHTML = "";
      var ph = document.createElement("option");
      ph.value = ""; ph.textContent = slots.length ? "Choose a time" : "No times available";
      slotSelect.appendChild(ph);
      slotGrid.innerHTML = "";
      slots.forEach(function (s) {
        var opt = document.createElement("option");
        opt.value = s.id; opt.textContent = s.label;
        if (String(s.id) === String(initialSlot)) opt.selected = true;
        slotSelect.appendChild(opt);

        var b = document.createElement("button");
        b.type = "button"; b.className = "slot-btn"; b.textContent = s.label;
        b.setAttribute("aria-pressed", "false");
        if (String(s.id) === String(initialSlot)) { b.classList.add("active"); b.setAttribute("aria-pressed", "true"); }
        b.addEventListener("click", function () {
          slotSelect.value = s.id;
          slotGrid.querySelectorAll(".slot-btn").forEach(function (x) { x.classList.remove("active"); x.setAttribute("aria-pressed", "false"); });
          b.classList.add("active"); b.setAttribute("aria-pressed", "true");
        });
        slotGrid.appendChild(b);
      });
      slotMsg.textContent = message || (slots.length ? "Tap a time to select it." : "");
      // Hide the plain dropdown when tap-friendly buttons exist (keep it visible if it shows an error).
      var wrap = slotSelect.closest(".slot-select-wrap");
      wrap.hidden = !wrap.querySelector(".is-invalid");
    };

    var loadSlots = function () {
      var d = dateInput.value;
      document.querySelectorAll(".date-chip").forEach(function (c) { c.classList.toggle("active", c.dataset.date === d); });
      if (!d) { renderSlots([], "Choose a date to see available times."); return; }
      slotMsg.textContent = "Loading available times…";
      fetch(slotsUrl + "?date=" + encodeURIComponent(d), { headers: { "Accept": "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (data) { renderSlots(data.slots || [], data.message); })
        .catch(function () { slotMsg.textContent = "Could not load times. Please pick from the list."; slotSelect.closest(".slot-select-wrap").hidden = false; });
    };

    document.querySelectorAll(".date-chip").forEach(function (chip) {
      chip.addEventListener("click", function () { dateInput.value = chip.dataset.date; initialSlot = ""; loadSlots(); });
    });
    dateInput.addEventListener("change", function () { initialSlot = ""; loadSlots(); });
    // Start with the first open day selected so times show immediately.
    var firstChip = document.querySelector(".date-chip");
    if (!dateInput.value && firstChip) dateInput.value = firstChip.dataset.date;
    loadSlots();
  }
})();
