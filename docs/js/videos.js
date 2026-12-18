/* PowerSpout manuals: play YouTube links in a pop-up player on the page.
   Any YouTube link in the page content opens here (the Videos page's thumbnail
   tiles and the plain links on other pages). Ctrl/Cmd/Shift-click or middle-click
   still opens YouTube as normal. The player uses youtube-nocookie.com, so
   nothing from YouTube loads until someone clicks a video. */
(function () {
  "use strict";

  function seconds(t) {
    if (!t) return 0;
    if (/^\d+$/.test(t)) return parseInt(t, 10);
    var m = /^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/.exec(t);
    return m ? (+(m[1] || 0)) * 3600 + (+(m[2] || 0)) * 60 + (+(m[3] || 0)) : 0;
  }

  // {id, list, start} for a YouTube link, or null for anything else
  function parse(href) {
    var u;
    try { u = new URL(href); } catch (e) { return null; }
    var host = u.hostname.replace(/^(www|m)\./, "");
    var q = u.searchParams, id = null;
    if (host === "youtu.be") {
      id = u.pathname.slice(1).split("/")[0];
    } else if (host === "youtube.com") {
      if (u.pathname === "/watch") id = q.get("v");
      else if (u.pathname !== "/playlist") return null;
    } else {
      return null;
    }
    var list = id ? null : q.get("list");
    if (!id && !list) return null;
    return { id: id, list: list, start: seconds(q.get("t") || q.get("start")) };
  }

  function embedUrl(v) {
    var base = "https://www.youtube-nocookie.com/embed/";
    if (v.id) {
      return base + encodeURIComponent(v.id) + "?autoplay=1&rel=0" +
        (v.start ? "&start=" + v.start : "");
    }
    return base + "videoseries?list=" + encodeURIComponent(v.list) + "&autoplay=1&rel=0";
  }

  var dialog, frame, titleEl, ytLink;

  function build() {
    dialog = document.createElement("dialog");
    dialog.className = "vplayer";
    dialog.innerHTML =
      '<div class="vplayer__frame"></div>' +
      '<div class="vplayer__bar">' +
      '<span class="vplayer__title"></span>' +
      '<a class="vplayer__yt" target="_blank" rel="noopener">Watch on YouTube</a>' +
      '<button type="button" class="vplayer__close" aria-label="Close">&times;</button>' +
      "</div>";
    frame = dialog.querySelector(".vplayer__frame");
    titleEl = dialog.querySelector(".vplayer__title");
    ytLink = dialog.querySelector(".vplayer__yt");
    dialog.querySelector(".vplayer__close").addEventListener("click", function () { dialog.close(); });
    // a click on the dark backdrop lands on the dialog itself: close
    dialog.addEventListener("click", function (e) { if (e.target === dialog) dialog.close(); });
    // stop the video when the player closes
    dialog.addEventListener("close", function () { frame.textContent = ""; });
    // the player link goes to YouTube: close the pop-up behind it
    ytLink.addEventListener("click", function () { dialog.close(); });
  }

  function open(v, href, title) {
    if (!dialog) build();
    if (!document.body.contains(dialog)) document.body.appendChild(dialog);
    var iframe = document.createElement("iframe");
    iframe.src = embedUrl(v);
    iframe.title = title;
    iframe.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    iframe.allowFullscreen = true;
    iframe.referrerPolicy = "strict-origin-when-cross-origin";
    frame.textContent = "";
    frame.appendChild(iframe);
    titleEl.textContent = title;
    ytLink.href = href;
    dialog.showModal();
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest && e.target.closest(".md-content a[href]");
    if (!a || typeof HTMLDialogElement === "undefined") return;
    var v = parse(a.href);
    if (!v) return;
    e.preventDefault();
    var t = a.querySelector(".vtile__title");
    open(v, a.href, (t ? t.textContent : a.textContent).trim());
  });
})();
