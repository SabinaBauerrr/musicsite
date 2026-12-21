document.querySelectorAll('input[type="password"]').forEach(input => {
    const wrap = document.createElement('span');
    wrap.className = 'password-wrap';
    input.before(wrap);
    wrap.append(input);

    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'password-toggle';

    const eye =
        '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" ' +
        'stroke="currentColor" stroke-width="1.7" aria-hidden="true">' +
        '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12Z"/>' +
        '<circle cx="12" cy="12" r="3"/></svg>';

    function update() {
        const visible = input.type === 'text';

        button.innerHTML = eye + (visible ? '<span class="eye-slash"></span>' : '');
        button.setAttribute('aria-label', visible ? 'Скрыть пароль' : 'Показать пароль');
        button.title = button.getAttribute('aria-label');
        button.setAttribute('aria-pressed', String(visible));
    }

    button.addEventListener('click', () => {
        input.type = input.type === 'password' ? 'text' : 'password';
        update();
    });

    wrap.append(button);
    update();
});
