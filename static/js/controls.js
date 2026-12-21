(() => {
    function enhance(select) {
        if (select.dataset.enhanced) {
            return;
        }

        select.dataset.enhanced = '1';

        const wrapper = document.createElement('div');
        wrapper.className = 'styled-select';
        select.before(wrapper);
        wrapper.append(select);

        select.classList.add('native-select');
        select.tabIndex = -1;

        const button = document.createElement('button');
        button.type = 'button';
        button.setAttribute('aria-expanded', 'false');

        const list = document.createElement('ul');
        list.hidden = true;

        const hint = document.createElement('small');
        wrapper.append(button, list, hint);

        function close() {
            list.hidden = true;
            button.setAttribute('aria-expanded', 'false');
        }

        function sync() {
            hint.textContent = select.selectedOptions[0]?.dataset.hint || '';
            hint.hidden = !hint.textContent;

            button.textContent =
                (select.selectedOptions[0]?.textContent || 'Выбрать') + ' ▾';

            list.replaceChildren();

            for (const option of select.options) {
                if (option.hidden || option.disabled) {
                    continue;
                }

                const item = document.createElement('li');
                const choice = document.createElement('button');

                choice.type = 'button';
                choice.textContent = option.textContent;

                if (option.dataset.hint) {
                    choice.title = option.dataset.hint;
                }

                choice.setAttribute('aria-selected', String(option.selected));

                choice.onclick = () => {
                    select.value = option.value;
                    select.dispatchEvent(new Event('change', { bubbles: true }));
                    close();
                    button.focus();
                };

                item.append(choice);
                list.append(item);
            }
        }

        button.onclick = () => {
            sync();
            list.hidden = !list.hidden;

            button.setAttribute('aria-expanded', String(!list.hidden));

            if (!list.hidden) {
                list.querySelector('button')?.focus();
            }
        };

        select.addEventListener('change', sync);
        select.addEventListener('invalid', () => button.focus());

        new MutationObserver(sync).observe(select, {
            subtree: true,
            attributes: true,
            childList: true
        });

        wrapper.addEventListener('keydown', event => {
            if (event.key === 'Escape') {
                close();
                button.focus();
            }

            if (['ArrowDown', 'ArrowUp'].includes(event.key)) {
                event.preventDefault();

                const choices = [...list.querySelectorAll('button')];
                const step = event.key === 'ArrowDown' ? 1 : -1;
                const current = choices.indexOf(document.activeElement);
                const next = (current + step + choices.length) % choices.length;

                choices[next]?.focus();
            }
        });

        document.addEventListener('click', event => {
            if (!wrapper.contains(event.target)) {
                close();
            }
        });

        sync();
    }

    function filters() {
        const host = document.querySelector('[data-filters]');
        const table = document.querySelector('.table table');

        if (!host || !table) {
            return;
        }

        const headings = [...table.querySelectorAll('th')]
            .map(el => el.textContent.trim());
        const rows = [...table.tBodies[0].rows];
        const nameIndex = headings.findIndex(
            text => ['Имя', 'Ученик', 'Автор'].includes(text)
        );
        const dateIndex = headings.findIndex(text => text.startsWith('Дата'));
        const statusIndex = headings.findIndex(
            text => ['Статус', 'Опубликован'].includes(text)
        );

        const controls = {};

        function add(key, label, values) {
            const wrapper = document.createElement('label');
            wrapper.textContent = label;

            const input = document.createElement(values ? 'select' : 'input');

            if (values) {
                for (const [value, name] of values) {
                    input.add(new Option(name, value));
                }
            } else {
                input.type = 'date';
            }

            wrapper.append(input);
            host.append(wrapper);
            controls[key] = input;
            input.addEventListener('change', apply);
        }

        if (nameIndex >= 0) {
            add('sort', 'По фамилии', [
                ['', 'Исходный порядок'],
                ['asc', 'А–Я'],
                ['desc', 'Я–А']
            ]);
        }

        if (dateIndex >= 0) {
            add('from', 'Дата от');
            add('to', 'Дата до');
        }

        if (statusIndex >= 0) {
            const statuses = [...new Set(
                rows.map(row => row.cells[statusIndex]?.textContent.trim())
                    .filter(Boolean)
            )];

            add('status', headings[statusIndex], [
                ['', 'Все'],
                ...statuses.map(status => [status, status])
            ]);
        }

        function apply() {
            const value = key => controls[key]?.value || '';
            const sorted = [...rows];

            if (value('sort')) {
                sorted.sort((a, b) =>
                    (a.cells[nameIndex]?.textContent || '').localeCompare(
                        b.cells[nameIndex]?.textContent || '',
                        'ru'
                    ) * (value('sort') === 'desc' ? -1 : 1)
                );
            }

            for (const row of sorted) {
                const parts = (row.cells[dateIndex]?.textContent || '')
                    .match(/(\d{2})\.(\d{2})\.(\d{4})/);
                const iso = parts ? `${parts[3]}-${parts[2]}-${parts[1]}` : '';

                row.hidden = !!(
                    (value('status') &&
                        row.cells[statusIndex]?.textContent.trim() !== value('status')) ||
                    (value('from') && iso < value('from')) ||
                    (value('to') && iso > value('to'))
                );

                table.tBodies[0].append(row);
            }
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        filters();
        document.querySelectorAll('select').forEach(enhance);

        document.querySelectorAll('[data-select-all]').forEach(input => {
            input.onchange = () => {
                input.closest('fieldset')
                    .querySelectorAll('[name=lesson]')
                    .forEach(checkbox => {
                        checkbox.checked = input.checked;
                    });
            };
        });

        document.querySelectorAll('input[type=file]').forEach(input => {
            const name = document.createElement('span');
            name.className = 'file-name';
            input.after(name);

            input.onchange = () => {
                name.textContent = input.files[0]?.name || '';
            };

            input.form
                .querySelector('button[type=submit],button:not([type])')
                ?.classList.add('upload-submit');
        });
    });
})();
