(function () {
  'use strict';

  const { dom, finishLoading } = window.Trashbolt;
  const { byId, setVisible } = dom;

  const editProfileModal = byId('edit-profile-modal');
  byId('open-edit-profile').addEventListener('click', () => setVisible(editProfileModal, true));
  ['close-edit-profile', 'cancel-edit-profile'].forEach((id) => {
    byId(id).addEventListener('click', () => setVisible(editProfileModal, false));
  });

  const addressModal = byId('address-modal');
  const addressForm = byId('address-form');
  const addressTitle = byId('address-modal-title');
  const labelInput = byId('addr-label');
  const streetInput = byId('addr-street');
  const areaInput = byId('addr-area');

  byId('open-add-address').addEventListener('click', () => {
    addressForm.action = addressForm.dataset.addUrl || addressForm.action;
    addressTitle.textContent = 'Add New Address';
    labelInput.value = '';
    streetInput.value = '';
    areaInput.value = '';
    setVisible(addressModal, true);
  });
  ['close-address-modal', 'cancel-address-modal'].forEach((id) => {
    byId(id).addEventListener('click', () => setVisible(addressModal, false));
  });

  document.querySelectorAll('[data-edit-address]').forEach((button) => {
    button.addEventListener('click', () => {
      addressForm.action = button.dataset.url;
      addressTitle.textContent = 'Edit Address';
      labelInput.value = button.dataset.label || '';
      streetInput.value = button.dataset.street || '';
      areaInput.value = button.dataset.area || '';
      setVisible(addressModal, true);
    });
  });

  const logoutModal = byId('logout-modal');
  byId('open-logout').addEventListener('click', () => setVisible(logoutModal, true));
  byId('cancel-logout').addEventListener('click', () => setVisible(logoutModal, false));

  if (addressModal.dataset.openOnLoad === 'true') {
    setVisible(addressModal, true);
  }
  if (document.querySelector('#edit-profile-form .text-error')) {
    setVisible(editProfileModal, true);
  }

  finishLoading('profile', 170);
})();
