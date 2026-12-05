document.addEventListener('DOMContentLoaded', () => {
    // Enable Bootstrap tooltips where present
    const tooltipTriggers = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltipTriggers.forEach((el) => {
        if (window.bootstrap && window.bootstrap.Tooltip) {
            new window.bootstrap.Tooltip(el);
        }
    });

    // Automatic Warranty Expiry Date Calculation
    const startInput = document.getElementById('id_start_date');
    const durationInput = document.getElementById('id_duration_months');
    const expiryInput = document.getElementById('id_expiry_date');
    const purchaseDateInput = document.getElementById('id_purchase_date');
    const recalcBtn = document.getElementById('recalcExpiryBtn');
    const expiryHint = document.getElementById('expiryCalcHint');

    let manualExpiryOverride = false;
    let manualStartOverride = false;

    function addMonthsToISODate(isoDate, monthsToAdd) {
        const parts = isoDate.split('-').map(Number);
        if (parts.length !== 3 || parts.some(Number.isNaN)) {
            return '';
        }
        const [year, month, day] = parts;
        const totalMonths = (year * 12) + (month - 1) + monthsToAdd;
        const targetYear = Math.floor(totalMonths / 12);
        const targetMonthIndex = totalMonths % 12;

        // Clamp day to last day of target month (matches python-dateutil relativedelta)
        const lastDayOfTargetMonth = new Date(targetYear, targetMonthIndex + 1, 0).getDate();
        const targetDay = Math.min(day, lastDayOfTargetMonth);

        const mm = String(targetMonthIndex + 1).padStart(2, '0');
        const dd = String(targetDay).padStart(2, '0');
        return `${targetYear}-${mm}-${dd}`;
    }

    function updateExpiryDate(force = false) {
        if (!startInput || !durationInput || !expiryInput) return;
        if (manualExpiryOverride && !force) return;

        const startVal = startInput.value;
        const durationVal = parseInt(durationInput.value, 10);

        if (startVal && !Number.isNaN(durationVal) && durationVal >= 0) {
            const calculated = addMonthsToISODate(startVal, durationVal);
            if (calculated) {
                expiryInput.value = calculated;
                if (expiryHint) {
                    expiryHint.textContent = `Auto-calculated (${durationVal} months from start date).`;
                }
            }
        }
    }

    if (startInput && durationInput && expiryInput) {
        // On edit pages, if expiry_date already differs from calculated value, treat as manual override
        if (expiryInput.value && startInput.value && durationInput.value !== '') {
            const expected = addMonthsToISODate(startInput.value, parseInt(durationInput.value, 10));
            if (expected && expected !== expiryInput.value) {
                manualExpiryOverride = true;
                if (expiryHint) {
                    expiryHint.textContent = 'Custom expiry date set. Click Recalculate to sync with duration.';
                }
            }
        } else if (!expiryInput.value) {
            updateExpiryDate(true);
        }

        startInput.addEventListener('change', () => {
            manualStartOverride = true;
            updateExpiryDate(false);
        });
        durationInput.addEventListener('input', () => updateExpiryDate(false));
        durationInput.addEventListener('change', () => updateExpiryDate(false));

        expiryInput.addEventListener('change', () => {
            manualExpiryOverride = true;
            if (expiryHint) {
                expiryHint.textContent = 'Custom expiry date entered manually.';
            }
        });

        if (recalcBtn) {
            recalcBtn.addEventListener('click', () => {
                manualExpiryOverride = false;
                updateExpiryDate(true);
            });
        }
    }

    // Sync warranty start date with purchase date on new product creation if untouched
    if (purchaseDateInput && startInput && !document.body.dataset.isEdit) {
        purchaseDateInput.addEventListener('change', () => {
            if (!manualStartOverride && purchaseDateInput.value) {
                startInput.value = purchaseDateInput.value;
                updateExpiryDate(false);
            }
        });
    }

    // Live Image Preview on Product Upload Form
    const imageInput = document.getElementById('id_product_image');
    const imagePreview = document.getElementById('productImagePreview');
    if (imageInput && imagePreview) {
        imageInput.addEventListener('change', (event) => {
            const file = event.target.files && event.target.files[0];
            if (file && file.type.startsWith('image/')) {
                const reader = new FileReader();
                reader.onload = (e) => {
                    imagePreview.src = e.target.result;
                    imagePreview.classList.remove('d-none');
                };
                reader.readAsDataURL(file);
            }
        });
    }
});
