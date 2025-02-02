// =========================================================================== #
// Author and Copyright © Harald Hanöfner
// MIT License
// =========================================================================== #

function toggle_collapsible_pane() {
  var collection = document.getElementsByClassName("collapsible");
  var i;
  for (i = 0; i < collection.length; i++) {
    subelement = collection[i]
    var content = subelement.nextElementSibling;
    if (content.style.display === "block") {
      content.style.display = "none";
    } else {
      content.style.display = "block";
    }
  }
}
