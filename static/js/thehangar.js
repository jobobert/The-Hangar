// Global utilities for The Hangar

function searchSelect(searchForID, searchInID) {
    var input = document.getElementById(searchForID).value.toLowerCase();
    var output = document.getElementById(searchInID).options;
    for (var i = 0; i < output.length; i++) {
        if (output[i].text.toLowerCase().indexOf(input) < 0) {
            output[i].style.display = "none";
            output[i].setAttribute('style', 'display:none');
        } else {
            output[i].style.display = "";
            output[i].setAttribute('style', 'display:');
        }
    }
}

function enableButton(id) {
    document.getElementById(id).classList.remove("btn-outline-primary");
    document.getElementById(id).classList.add("btn-primary");
}

function inchToMm(from, to) {
    var inch = document.getElementById(from).value;
    document.getElementById(to).value = inch * 25.4;
}

function gramToOz(from, to) {
    var gram = document.getElementById(from).value;
    document.getElementById(to).value = gram / 28.35;
}

function dm2ToSqin(from, to) {
    var dm2 = document.getElementById(from).value;
    document.getElementById(to).value = dm2 * 15.5;
}

document.addEventListener('DOMContentLoaded', function () {
    var path = window.location.pathname;
    var currentUrl = path + window.location.search;
    var isEditPage = /\/(update|add|edit)[^/]*(\/|$)/.test(path);

    var stack = [];
    try { stack = JSON.parse(sessionStorage.getItem('hangar_nav_stack') || '[]'); } catch (e) {}

    if (!isEditPage) {
        if (stack.length === 0 || stack[stack.length - 1] !== currentUrl) {
            stack.push(currentUrl);
            if (stack.length > 30) stack.shift();
            try { sessionStorage.setItem('hangar_nav_stack', JSON.stringify(stack)); } catch (e) {}
        }
    }

    var canGoBack = isEditPage ? stack.length > 0 : stack.length > 1;
    var goBackWrap = document.getElementById('go-back-wrap');
    if (goBackWrap && canGoBack) goBackWrap.style.display = '';

    var goBackLink = document.getElementById('go-back-link');
    if (goBackLink) {
        goBackLink.onclick = function (e) {
            e.preventDefault();
            var s = [];
            try { s = JSON.parse(sessionStorage.getItem('hangar_nav_stack') || '[]'); } catch (e) {}
            if (isEditPage) {
                if (s.length > 0) window.location.href = s[s.length - 1];
                else history.back();
            } else {
                if (s[s.length - 1] === currentUrl) s.pop();
                if (s.length > 0) {
                    try { sessionStorage.setItem('hangar_nav_stack', JSON.stringify(s)); } catch (e) {}
                    window.location.href = s[s.length - 1];
                } else {
                    history.back();
                }
            }
        };
    }
});

$(document).ready(function () {
    $("textarea:not(.no-markitup)").markItUp(mySettings);
    $('img').on("error", function () {
        $(this).attr('src', window._hangarNopicture || '');
    });
    $('#model-details > table').addClass('table');
    $('.string').addClass('form-control');
    $('select').addClass('form-control');
});

// Fold empty cards on the model page to their header (card_empty() in
// models/m_thehangar.py marks them) and add the button that opens each one.
// Both happen here so a card can never be folded without a way to open it.
function foldEmptyCards() {
    document.querySelectorAll('.card.is-empty:not([data-fold])').forEach(function (card) {
        var footer = card.querySelector(':scope > .card-footer'), header = card.querySelector('.card-header');
        card.dataset.fold = '1';
        card.classList.add('is-folded');
        if (!footer) return;    // these have their own link in the header
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'btn btn-link card-link th-new-link th-empty-add';
        b.textContent = 'Add';
        b.onclick = function () {
            card.classList.remove('is-folded');
            b.remove();
            var popup = footer.querySelector(':scope > [popovertarget]');
            if (popup) return popup.click();
            $(footer).find('.collapse').collapse('show');
            var field = footer.querySelector('input:not([type=hidden]):not([type=submit]), select, textarea');
            if (field) field.focus();
        };
        header.appendChild(b);
    });
}
$(foldEmptyCards);
$(document).ajaxComplete(function () { setTimeout(foldEmptyCards); });
