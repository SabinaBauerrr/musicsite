const contactNumber = '+79284170500';

function copyPhoneNumber() {
    return navigator.clipboard.writeText(contactNumber);
}

const phone = document.querySelector('#copy-phone');

if (phone) {
    phone.addEventListener('click', async () => {
        try {
            await copyPhoneNumber();
            phone.textContent = 'Номер скопирован';

            setTimeout(() => {
                phone.textContent = 'Мобильный телефон';
            }, 2200);
        } catch {
            phone.textContent = '+7 928 417-05-00';
        }
    });
}

document.querySelectorAll('[data-copy-phone]').forEach(button => {
    button.addEventListener('click', async () => {
        const toast = button.nextElementSibling;

        try {
            await copyPhoneNumber();
            toast.textContent = 'Номер скопирован';
        } catch {
            toast.textContent = 'Не удалось скопировать';
        }

        setTimeout(() => {
            toast.textContent = '';
        }, 2500);
    });
});

document.querySelectorAll('[data-spin-disc]').forEach(img => {
    const draw = () => {
        if (!img.naturalWidth) {
            return;
        }

        const canvas = document.createElement('canvas');
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        canvas.className = img.className;
        canvas.dataset.discCase = img.dataset.spinDisc;
        canvas.style.width = '100%';
        canvas.style.height = 'auto';
        canvas.style.aspectRatio = `${canvas.width}/${canvas.height}`;
        canvas.setAttribute('aria-hidden', 'true');

        const bounds = img.dataset.spinDisc.includes('30')
            ? [73, 1037]
            : img.dataset.spinDisc.includes('31')
                ? [0, 950]
                : [0, 1096];

        if (img.closest('.contact-art')) {
            canvas.style.width = '100%';
            canvas.style.aspectRatio = `${bounds[1]}/${canvas.height}`;
        }

        img.replaceWith(canvas);

        const ctx = canvas.getContext('2d');
        const pink = img.dataset.spinDisc.includes('32');
        const zebra = img.dataset.spinDisc.includes('31');
        const x = canvas.width * (zebra ? 0.503 : pink ? 0.493 : 0.5);
        const y = canvas.height * (zebra ? 0.485 : pink ? 0.51 : 0.51);
        const r = canvas.width * (zebra ? 0.322 : pink ? 0.335 : 0.35);
        const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

        function frame(t) {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            ctx.drawImage(img, 0, 0);

            ctx.save();
            ctx.beginPath();
            ctx.arc(x, y, r, 0, Math.PI * 2);
            ctx.clip();
            ctx.translate(x, y);
            ctx.rotate(reduced ? 0 : t / 5000);
            ctx.drawImage(img, -x, -y);
            ctx.restore();

            const edge = canvas.width * (zebra ? 0.245 : pink ? 0.23 : 0.22);
            ctx.drawImage(img, 0, 0, edge, canvas.height, 0, 0, edge, canvas.height);

            if (!reduced) {
                requestAnimationFrame(frame);
            }
        }

        requestAnimationFrame(frame);
    };

    if (img.complete) {
        draw();
    } else {
        img.addEventListener('load', draw, { once: true });
    }
});

const topButton = document.querySelector('.back-top');

if (topButton) {
    const syncTop = () => {
        topButton.hidden = window.scrollY < 350;
    };

    window.addEventListener('scroll', syncTop, { passive: true });
    syncTop();

    topButton.addEventListener('click', () => {
        window.scrollTo({
            top: 0,
            behavior: matchMedia('(prefers-reduced-motion: reduce)').matches
                ? 'instant'
                : 'smooth'
        });
    });
}

const stickyHeader = document.querySelector('.sticky-header');

if (stickyHeader) {
    const measure = () => {
        document.documentElement.style.setProperty(
            '--sticky-height',
            stickyHeader.offsetHeight + 'px'
        );
    };

    measure();
    new ResizeObserver(measure).observe(stickyHeader);
}

if (
    !matchMedia('(prefers-reduced-motion: reduce)').matches &&
    'IntersectionObserver' in window
) {
    const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (entry.isIntersecting) {
                entry.target.classList.add('reveal-in');
                observer.unobserve(entry.target);
            }
        }
    }, { threshold: 0.15 });

    document
        .querySelectorAll('.experience .stats,.cards article,.gallery img,.cta>div')
        .forEach(el => observer.observe(el));
}
