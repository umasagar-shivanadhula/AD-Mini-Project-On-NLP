// One script for every feature page: input tools, the API call and result views.
(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const { showToast } = window.NLPHub;

  const workspace = $("workspace");
  const { feature, title, endpoint, login } = workspace.dataset;
  const MAX = Number(workspace.dataset.max);
  const textArea = $("text");
  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

  let controller = null; // the request in flight, if any
  let slowTimer = null;
  let copyText = "";

  /* ---------- DOM helpers (textContent keeps user text safe) ---------- */
  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function svg(tag, attributes) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, value));
    return node;
  }

  const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
  const percent = (fraction) => `${(fraction * 100).toFixed(1)}%`;
  const capitalize = (word) => word.charAt(0).toUpperCase() + word.slice(1);
  const plural = (count, word) => `${count.toLocaleString("en-US")} ${word}${count === 1 ? "" : "s"}`;

  function meter(label, fraction, value, className = "") {
    const row = el("div", `meter ${className}`.trim());
    const track = el("div", "meter__track");
    track.setAttribute("aria-hidden", "true");
    const fill = el("span");
    fill.style.width = `${clamp(fraction, 0, 1) * 100}%`;
    track.append(fill);
    row.append(el("span", "meter__label", label), track, el("span", "meter__value", value));
    return row;
  }

  function stat(label, value) {
    const box = el("div", "stat");
    box.append(el("dt", "", label), el("dd", "", value));
    return box;
  }

  /* ---------- Result views: each returns { nodes, text } ---------- */
  function gauge(polarity) {
    const picture = svg("svg", {
      viewBox: "0 0 200 112", class: "gauge", role: "img",
      "aria-label": `Polarity ${polarity} on a scale from -1 (negative) to 1 (positive)`,
    });
    const arc = (from, to, className) => {
      // Maps a polarity range onto a half circle of radius 84 centred at (100, 100).
      const point = (value) => {
        const angle = Math.PI * (1 - (value + 1) / 2);
        return `${100 + 84 * Math.cos(angle)} ${100 - 84 * Math.sin(angle)}`;
      };
      return svg("path", { d: `M ${point(from)} A 84 84 0 0 1 ${point(to)}`, class: className });
    };
    const needle = svg("line", { x1: 100, y1: 100, x2: 100, y2: 32, class: "gauge__needle" });
    needle.style.transform = `rotate(${clamp(polarity, -1, 1) * 90}deg)`;
    picture.append(
      arc(-1, -0.11, "gauge__negative"), arc(-0.09, 0.09, "gauge__neutral"),
      arc(0.11, 1, "gauge__positive"), needle,
      svg("circle", { cx: 100, cy: 100, r: 7, class: "gauge__hub" }));
    return picture;
  }

  const views = {
    sentiment(data) {
      const scale = el("div", "gauge__scale");
      scale.append(el("span", "", "Negative"), el("span", "", "Positive"));
      const badge = el("p", "verdict");
      badge.append(el("span", `badge badge--${data.label.toLowerCase()}`, data.label));
      const stats = el("dl", "stats");
      stats.append(stat("Polarity", String(data.polarity)),
        stat("Subjectivity", String(data.subjectivity)));
      return {
        nodes: [gauge(data.polarity), scale, badge, stats,
          el("p", "muted", "Polarity runs from -1 (negative) to 1 (positive). Subjectivity runs from 0 (factual) to 1 (opinion).")],
        text: `Sentiment: ${data.label}\nPolarity: ${data.polarity}\nSubjectivity: ${data.subjectivity}`,
      };
    },

    summarize(data) {
      const ratio = data.original_words ? data.summary_words / data.original_words : 0;
      const share = `${Math.round(ratio * 100)}%`;
      const stats = el("dl", "stats");
      stats.append(stat("Original", plural(data.original_words, "word")),
        stat("Summary", plural(data.summary_words, "word")));
      const nodes = [el("p", "summary-card", data.summary), stats,
        meter("Compression ratio", ratio, `${share}: the summary's length compared with your text`,
          "meter--stacked")];
      if (data.truncated) {
        nodes.push(el("p", "notice", "Your text was longer than the model can read, so only the first part was summarized."));
      }
      return { nodes, text: data.summary };
    },

    keywords(data) {
      const list = el("ul", "chips chips--large");
      data.keywords.forEach(({ term, count }) => {
        const chip = el("li", "chip", term);
        const badge = el("span", "chip__count", String(count));
        badge.setAttribute("aria-label", `appears ${plural(count, "time")}`);
        chip.append(" ", badge);
        list.append(chip);
      });
      return {
        nodes: [list, el("p", "muted", "The number shows how often each term appears.")],
        text: data.keywords.map((k) => `${k.term} (${k.count})`).join(", "),
      };
    },

    classify(data) {
      const verdict = el("p", "verdict");
      verdict.append("Best match: ", el("strong", "", capitalize(data.category)));
      return {
        nodes: [verdict, ...data.scores.map((s, index) =>
          meter(capitalize(s.label), s.score, percent(s.score), index === 0 ? "meter--top" : ""))],
        text: `Category: ${data.category}\n` +
          data.scores.map((s) => `${s.label}: ${percent(s.score)}`).join("\n"),
      };
    },
  };

  // Used by any new module that does not have its own view yet.
  function genericView(data) {
    const list = el("dl", "generic");
    const lines = [];
    for (const [key, value] of Object.entries(data)) {
      const label = capitalize(key.replaceAll("_", " "));
      const shown = value !== null && typeof value === "object" ? JSON.stringify(value) : String(value);
      list.append(el("dt", "", label), el("dd", "", shown));
      lines.push(`${label}: ${shown}`);
    }
    return { nodes: [list], text: lines.join("\n") };
  }

  /* ---------- Page state ---------- */
  function setState(state) { // "empty" | "loading" | "result"
    $("empty").hidden = state !== "empty";
    $("loading").hidden = state !== "loading";
    $("result").hidden = state !== "result";
    $("copy").disabled = state !== "result";
    $("run").disabled = state === "loading";
    clearTimeout(slowTimer);
    $("slow-note").hidden = true;
    if (state === "loading") slowTimer = setTimeout(() => { $("slow-note").hidden = false; }, 4000);
  }

  function reset() {
    if (controller) controller.abort();
    controller = null;
    copyText = "";
    $("result").replaceChildren();
    setState("empty");
  }

  function updateCounter() {
    const value = textArea.value;
    const words = value.trim() ? value.trim().split(/\s+/).length : 0;
    $("words").textContent = plural(words, "word");
    $("chars").textContent = `${value.length.toLocaleString("en-US")} / ${MAX.toLocaleString("en-US")} characters`;
  }

  function replaceText(value) {
    reset(); // an old result would not match the new text
    textArea.value = value;
    textArea.removeAttribute("aria-invalid");
    updateCounter();
    textArea.focus();
  }

  /* ---------- API call ---------- */
  class UserError extends Error {
    constructor(message, link = null) {
      super(message);
      this.link = link;
    }
  }

  async function requestAnalysis(text, signal) {
    let response;
    try {
      response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken },
        body: JSON.stringify({ text }),
        signal,
      });
    } catch (error) {
      if (error.name === "AbortError") throw error;
      throw new UserError("Could not reach the server. Check your connection and that the app is running.");
    }
    const data = await response.json().catch(() => null);
    if (response.status === 401) {
      throw new UserError("Your login has ended.", { href: login, label: "Log in again" });
    }
    if (!response.ok || data === null) {
      throw new UserError((data && data.error) ||
        `The server sent an unexpected reply (status ${response.status}). Try again.`);
    }
    return data;
  }

  async function analyse(event) {
    event.preventDefault();
    if (!textArea.value.trim()) {
      textArea.setAttribute("aria-invalid", "true");
      textArea.focus();
      showToast("Enter some text first.", "error");
      return;
    }
    reset();
    const current = new AbortController();
    controller = current;
    setState("loading");
    try {
      const data = await requestAnalysis(textArea.value, current.signal);
      if (current !== controller) return; // the user cleared or changed the text
      let view;
      try {
        view = (views[feature] || genericView)(data);
      } catch (error) {
        view = genericView(data);
      }
      copyText = view.text;
      setState("result"); // show the live region first, so the result is announced
      $("result").replaceChildren(...view.nodes);
    } catch (error) {
      if (current !== controller || error.name === "AbortError") return;
      setState("empty");
      const known = error instanceof UserError;
      showToast(known ? error.message : "Something went wrong. Try again.", "error",
        known ? error.link : null);
    }
  }

  /* ---------- Copy ---------- */
  async function copyResult() {
    try {
      await navigator.clipboard.writeText(copyText);
    } catch (error) {
      // Fallback for browsers or contexts without the Clipboard API.
      const helper = el("textarea", "visually-hidden");
      helper.value = copyText;
      document.body.append(helper);
      helper.select();
      const copied = document.execCommand("copy");
      helper.remove();
      $("copy").focus();
      if (!copied) {
        showToast("Could not copy. Select the result and copy it yourself.", "error");
        return;
      }
    }
    showToast(`${title} result copied.`, "success");
  }

  /* ---------- Events ---------- */
  $("form").addEventListener("submit", analyse);
  $("copy").addEventListener("click", copyResult);
  $("clear").addEventListener("click", () => replaceText(""));
  const sample = $("sample");
  if (sample) sample.addEventListener("click", () => replaceText(sample.dataset.sample));

  textArea.addEventListener("input", () => {
    textArea.removeAttribute("aria-invalid");
    updateCounter();
  });
  textArea.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !$("run").disabled) {
      $("form").requestSubmit();
    }
  });

  $("file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    if (!file) return;
    try {
      const content = await file.text();
      replaceText(content.slice(0, MAX));
      if (content.length > MAX) {
        showToast(`The file was trimmed to ${MAX.toLocaleString("en-US")} characters.`, "info");
      }
    } catch (error) {
      showToast("Could not read that file.", "error");
    }
    event.target.value = ""; // lets the same file be loaded again
  });

  updateCounter(); // the browser may restore text after navigating back
})();
