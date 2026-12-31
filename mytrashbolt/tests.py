from django.test import TestCase
from django.urls import reverse

from accounts.models import User, UserProfile

from .models import SavedAddress


class MyTrashboltProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profile@example.com",
            full_name="Profile User",
            is_active=True,
        )
        UserProfile.objects.create(user=self.user, phone_number="+2348012345678")
        self.client.force_login(self.user)

    def test_profile_displays_real_details_and_empty_address_state(self):
        response = self.client.get(reverse("mytrashbolt:profile"))
        self.assertContains(response, "MyTrashbolt")
        self.assertContains(response, "Profile User")
        self.assertContains(response, "profile@example.com")
        self.assertContains(response, "+2348012345678")
        self.assertContains(response, "No saved addresses yet.")
        self.assertNotContains(response, "Chinedu Okafor")
        self.assertContains(response, 'id="address-modal" data-open-on-load="false"')
        self.assertContains(response, "js/pages/profile.js?v=2")

    def test_invalid_address_submission_reopens_modal_for_validation_errors(self):
        response = self.client.post(
            reverse("mytrashbolt:address_add"),
            {"label": "", "street": "", "area": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="address-modal" data-open-on-load="true"')
        self.assertTrue(response.context["address_form"].errors)

    def test_profile_update_changes_name_and_phone_and_keeps_email(self):
        response = self.client.post(
            reverse("mytrashbolt:profile"),
            {
                "action": "profile",
                "full_name": "Amina Bello",
                "phone_number": "8012345678",
            },
        )
        self.assertRedirects(response, reverse("mytrashbolt:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Amina Bello")
        self.assertEqual(self.user.profile.phone_number, "+2348012345678")
        self.assertEqual(self.user.email, "profile@example.com")

    def test_address_crud_is_user_scoped(self):
        add_response = self.client.post(
            reverse("mytrashbolt:address_add"),
            {"label": "Home", "street": "12 Main Street", "area": "New Owerri"},
        )
        self.assertRedirects(add_response, reverse("mytrashbolt:profile"))
        address = SavedAddress.objects.get(user=self.user)

        edit_response = self.client.post(
            reverse("mytrashbolt:address_edit", args=[address.pk]),
            {"label": "Office", "street": "30 Work Road", "area": "Ikenegbu"},
        )
        self.assertRedirects(edit_response, reverse("mytrashbolt:profile"))
        address.refresh_from_db()
        self.assertEqual(address.label, "Office")

        other = User.objects.create_user(
            email="other-profile@example.com",
            full_name="Other User",
            is_active=True,
        )
        other_address = SavedAddress.objects.create(
            user=other,
            label="Private",
            street="Private Street",
            area="Private Area",
        )
        self.assertEqual(
            self.client.post(
                reverse("mytrashbolt:address_edit", args=[other_address.pk]),
                {"label": "Hacked", "street": "Bad", "area": "Bad"},
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("mytrashbolt:address_delete", args=[other_address.pk]),
            ).status_code,
            404,
        )

        delete_response = self.client.post(
            reverse("mytrashbolt:address_delete", args=[address.pk])
        )
        self.assertRedirects(delete_response, reverse("mytrashbolt:profile"))
        self.assertFalse(SavedAddress.objects.filter(pk=address.pk).exists())

    def test_invalid_address_posts_work_without_existing_user_profile(self):
        UserProfile.objects.filter(user=self.user).delete()

        add_response = self.client.post(
            reverse("mytrashbolt:address_add"),
            {"label": "", "street": "   ", "area": ""},
        )
        self.assertEqual(add_response.status_code, 200)
        self.assertContains(add_response, "Please correct the highlighted address details.")
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())

        address = SavedAddress.objects.create(
            user=self.user,
            label="Home",
            street="12 Main Street",
            area="New Owerri",
        )
        UserProfile.objects.filter(user=self.user).delete()
        edit_response = self.client.post(
            reverse("mytrashbolt:address_edit", args=[address.pk]),
            {"label": "", "street": "   ", "area": ""},
        )
        self.assertEqual(edit_response.status_code, 200)
        self.assertContains(edit_response, "Please correct the highlighted address details.")
        self.assertTrue(UserProfile.objects.filter(user=self.user).exists())
