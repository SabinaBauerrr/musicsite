const selectedSubscription = document.querySelector('[name="subscription_id"]');
const applicationDirection = document.querySelector('[name="direction_id"]');
const applicationKind = document.querySelector('select[name="kind"]');

if (selectedSubscription && applicationDirection && applicationKind) {
    function clearSubscription() {
        selectedSubscription.value = '';
        applicationKind.querySelector('[value="regular"]').removeAttribute('data-hint');
    }

    applicationDirection.addEventListener('change', () => {
        if (applicationDirection.value !== selectedSubscription.dataset.direction) {
            clearSubscription();
        }
    });

    applicationKind.addEventListener('change', () => {
        if (applicationKind.value !== 'regular') {
            clearSubscription();
        }
    });
}
