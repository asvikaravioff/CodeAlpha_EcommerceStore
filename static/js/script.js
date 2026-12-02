document.addEventListener('DOMContentLoaded', () => {
  // Mobile navigation drawer
  const menuToggle = document.getElementById('mobile-menu-toggle');
  const mobileDrawer = document.getElementById('mobile-drawer');
  if (menuToggle && mobileDrawer) {
    menuToggle.addEventListener('click', () => {
      const open = mobileDrawer.classList.toggle('open');
      menuToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // Dismissible alerts
  document.querySelectorAll('.alert-close').forEach((btn) => {
    btn.addEventListener('click', () => {
      const alert = btn.closest('.alert');
      if (alert) alert.remove();
    });
  });

  // Product detail image gallery switcher & zoom modal
  const mainImageWrap = document.getElementById('detail-main-wrap');
  const mainImage = document.getElementById('detail-main-img');
  const thumbBtns = document.querySelectorAll('.detail-thumb-btn');
  const zoomModal = document.getElementById('image-zoom-modal');
  const zoomImg = document.getElementById('image-zoom-target');
  const zoomClose = document.getElementById('image-zoom-close');

  if (mainImage && thumbBtns.length) {
    thumbBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const src = btn.getAttribute('data-image-src');
        if (src) {
          mainImage.src = src;
          thumbBtns.forEach((b) => b.classList.remove('active'));
          btn.classList.add('active');
        }
      });
    });
  }

  if (mainImageWrap && mainImage && zoomModal && zoomImg) {
    mainImageWrap.addEventListener('click', () => {
      zoomImg.src = mainImage.src;
      zoomModal.classList.add('open');
    });
    if (zoomClose) {
      zoomClose.addEventListener('click', () => zoomModal.classList.remove('open'));
    }
    zoomModal.addEventListener('click', (e) => {
      if (e.target === zoomModal) zoomModal.classList.remove('open');
    });
  }

  // Quantity selector bounds on product detail
  document.querySelectorAll('[data-qty-wrapper]').forEach((wrapper) => {
    const input = wrapper.querySelector('input[type="number"]');
    const decBtn = wrapper.querySelector('[data-qty-dec]');
    const incBtn = wrapper.querySelector('[data-qty-inc]');
    if (!input) return;

    const min = parseInt(input.min || '1', 10);
    const max = parseInt(input.max || '999', 10);
    const clamp = (val) => Math.max(min, Math.min(max, isNaN(val) ? min : val));

    if (decBtn) {
      decBtn.addEventListener('click', () => {
        input.value = clamp(parseInt(input.value, 10) - 1);
      });
    }
    if (incBtn) {
      incBtn.addEventListener('click', () => {
        input.value = clamp(parseInt(input.value, 10) + 1);
      });
    }
    input.addEventListener('change', () => {
      input.value = clamp(parseInt(input.value, 10));
    });
  });

  function showToast(message) {
    let container = document.querySelector('.toast-container');
    if (!container) {
      container = document.createElement('div');
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
  }

  // Fetch API Add-to-Cart enhancement (preserves normal submit when "Buy Now" is clicked)
  document.querySelectorAll('form[data-ajax-cart]').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      const submitter = e.submitter;
      if (submitter && submitter.name === 'buy_now') {
        return; // Allow standard POST redirect to checkout
      }
      e.preventDefault();
      if (submitter) submitter.disabled = true;

      try {
        const formData = new FormData(form);
        const response = await fetch(form.action, {
          method: 'POST',
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          body: formData,
        });
        const data = await response.json();
        if (response.ok && data.ok) {
          document.querySelectorAll('[data-cart-count]').forEach((el) => {
            el.textContent = data.cart_count;
          });
          showToast(data.message || 'Added to cart.');
        } else {
          showToast(data.error || 'Could not update cart.');
        }
      } catch {
        form.submit();
      } finally {
        if (submitter) submitter.disabled = false;
      }
    });
  });
});
