(function () {
    'use strict';
    var button = document.getElementById('password-toggle');
    if (!button) return;
    var field = document.getElementById(button.getAttribute('aria-controls'));
    if (!field) return;
    button.addEventListener('click', function () {
        var reveal = field.type === 'password';
        field.type = reveal ? 'text' : 'password';
        button.setAttribute('aria-pressed', String(reveal));
        button.setAttribute('aria-label', reveal ? 'Ocultar contraseña' : 'Mostrar contraseña');
        button.querySelector('i').className = reveal ? 'fa fa-eye-slash' : 'fa fa-eye';
    });
}());
