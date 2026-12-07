/* New offer: show the line rows one by one, with an "Add another line" button.
   Progressive enhancement only: without JavaScript every row is shown and the form works the
   same. A row that has a value or an error always stays visible. */
(function () {
  "use strict";
  var rows = Array.prototype.slice.call(document.querySelectorAll("[data-line]"));
  var add = document.getElementById("add-line");
  if (rows.length < 2 || !add) {
    return;
  }

  function used(row) {
    if (row.querySelector(".has-error")) {
      return true;
    }
    return Array.prototype.some.call(row.querySelectorAll("input, select, textarea"), function (el) {
      return el.value.trim() !== "";
    });
  }

  function refresh() {
    add.hidden = !rows.some(function (row) { return row.hidden; });
  }

  var last = 0;
  rows.forEach(function (row, index) {
    if (used(row)) {
      last = index;
    }
  });
  rows.forEach(function (row, index) {
    row.hidden = index > last;
  });
  refresh();

  add.addEventListener("click", function () {
    var next = rows.filter(function (row) { return row.hidden; })[0];
    if (next) {
      next.hidden = false;
      var first = next.querySelector("select, input, textarea");
      if (first) {
        first.focus();
      }
    }
    refresh();
  });
})();
