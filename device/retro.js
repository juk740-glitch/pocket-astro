/* Shared by every page: dates, and text "printed" with letter images from
   img/retro/type.png. Old-engine rules: var and function only. */
var DAYS = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];
var MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
              "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

function pad(n) {
  return n < 10 ? "0" + n : "" + n;
}

function dateKey(d) {
  return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
}

/* Noon, so time zones can't shift the day. */
function keyToDate(key) {
  var p = key.split("-");
  return new Date(parseInt(p[0], 10), parseInt(p[1], 10) - 1, parseInt(p[2], 10), 12, 0, 0);
}

function shortDate(key) {
  var d = keyToDate(key);
  return MONTHS[d.getMonth()] + " " + pad(d.getDate());
}

/* The date asked for in the address (?date=2026-12-02), or the device's today. */
function wantedDate() {
  var m = location.search.match(/date=(\d{4}-\d{2}-\d{2})/);
  return m ? m[1] : dateKey(new Date());
}

function findDay(key) {
  var i;
  if (typeof PA_DAYS === "undefined") { return null; }
  for (i = 0; i < PA_DAYS.length; i++) {
    if (PA_DAYS[i].date === key) { return PA_DAYS[i]; }
  }
  return null;
}

/* Print one line of capitals at x, y inside an element. Each letter is 10
   pixels wide. Characters with no letter image are left blank. */
function typeOut(parent, x, y, text) {
  var line = document.createElement("div");
  var html = "";
  var i, code;
  text = text.toUpperCase();
  for (i = 0; i < text.length; i++) {
    code = text.charCodeAt(i);
    code = code === 176 ? 64 : code - 32;
    if (code > 0 && code <= 64) {
      html += '<span class="letter" style="left:' + (i * 10) +
              'px;background-position:-' + (code * 10) + 'px 0px"></span>';
    }
  }
  line.className = "line";
  line.style.left = x + "px";
  line.style.top = y + "px";
  line.innerHTML = html;
  parent.appendChild(line);
}

function addImage(parent, x, y, name, label) {
  var img = document.createElement("img");
  img.src = "img/retro/" + name.toLowerCase() + ".png";
  img.alt = label;
  img.style.left = x + "px";
  img.style.top = y + "px";
  parent.appendChild(img);
}

/* Draw the Moon's phase in ink. angle: 0 = New, 90 = First Quarter, 180 = Full. */
function drawMoon(canvas, angle) {
  var ctx = canvas.getContext("2d");
  var cx = canvas.width / 2, cy = canvas.height / 2, r = canvas.width / 2 - 4;
  var lit = "#f2f0e9", dark = "#121212";
  var w = Math.abs(Math.cos(angle * Math.PI / 180)) * r;
  ctx.fillStyle = dark;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2, false);
  ctx.fill();
  /* Lit half: right side while waxing, left side while waning. */
  ctx.fillStyle = lit;
  ctx.beginPath();
  if (angle < 180) {
    ctx.arc(cx, cy, r, -Math.PI / 2, Math.PI / 2, false);
  } else {
    ctx.arc(cx, cy, r, Math.PI / 2, Math.PI * 3 / 2, false);
  }
  ctx.fill();
  /* An ellipse widens the lit part (gibbous) or narrows it (crescent). */
  if (w > 0.5) {
    ctx.fillStyle = (angle > 90 && angle < 270) ? lit : dark;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(w / r, 1);
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, Math.PI * 2, false);
    ctx.restore();
    ctx.fill();
  }
  ctx.strokeStyle = dark;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2, false);
  ctx.stroke();
}
