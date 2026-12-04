from django.test import TestCase

# Create your tests here.
from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


def create_device(
    device_id="RTR-900",
    device_name="Example Edge Router",
    device_type=Device.DeviceType.ROUTER,
    ip_address="192.0.2.10",
    status=Device.Status.ONLINE,
    location="Chennai",
):
    return Device.objects.create(
        device_id=device_id,
        device_name=device_name,
        device_type=device_type,
        ip_address=ip_address,
        status=status,
        location=location,
    )


class DeviceModelTests(TestCase):
    def test_default_status_and_string_representation(self):
        device = Device.objects.create(
            device_id="RTR-901",
            device_name="Default Status Router",
            device_type=Device.DeviceType.ROUTER,
            ip_address="192.0.2.11",
            location="Bengaluru",
        )

        self.assertEqual(device.status, Device.Status.ONLINE)
        self.assertEqual(str(device), "RTR-901 - Default Status Router")
        self.assertIsNotNone(device.created_at)

    def test_device_id_is_unique(self):
        create_device()
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_device(device_name="Duplicate ID")


class DeviceAdminTests(TestCase):
    def test_device_is_registered_with_requested_admin_columns_and_filters(self):
        self.assertIn(Device, admin.site._registry)
        device_admin = admin.site._registry[Device]
        self.assertIsInstance(device_admin, DeviceAdmin)
        self.assertEqual(
            device_admin.list_display,
            ("device_id", "device_name", "device_type", "ip_address", "status", "location"),
        )
        self.assertEqual(device_admin.search_fields, ("device_id", "device_name", "ip_address"))
        self.assertEqual(device_admin.list_filter, ("device_type", "status"))
        self.assertEqual(device_admin.ordering, ("device_id",))

    def test_admin_lists_devices_for_staff_user(self):
        create_device()
        create_device(
            device_id="SWT-901",
            device_name="Example Access Switch",
            device_type=Device.DeviceType.SWITCH,
            ip_address="192.0.2.14",
        )
        user = get_user_model().objects.create_superuser(
            username="admin-test", email="admin-test@example.invalid", password="temporary-test-only"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("admin:devices_device_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Example Edge Router")
        self.assertContains(response, reverse("admin:devices_device_add"))
        search_response = self.client.get(
            reverse("admin:devices_device_changelist"), {"q": "Example Access"}
        )
        self.assertContains(search_response, "Example Access Switch")
        self.assertNotContains(search_response, "Example Edge Router")
        filtered_response = self.client.get(
            reverse("admin:devices_device_changelist"),
            {"device_type__exact": Device.DeviceType.ROUTER},
        )
        self.assertContains(filtered_response, "Example Edge Router")
        self.assertNotContains(filtered_response, "Example Access Switch")

    def test_admin_add_device_page_is_available(self):
        user = get_user_model().objects.create_superuser(
            username="admin-add-test",
            email="admin-add-test@example.invalid",
            password="temporary-test-only",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("admin:devices_device_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="device_id"')
        self.assertContains(response, 'name="device_name"')
        self.assertContains(response, 'name="ip_address"')


class DashboardTests(TestCase):
    def test_empty_dashboard_counts_and_add_device_link(self):
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_devices"], 0)
        self.assertEqual(response.context["online_devices"], 0)
        self.assertEqual(response.context["offline_devices"], 0)
        self.assertEqual(response.context["location_count"], 0)
        self.assertContains(response, reverse("admin:devices_device_add"))
        self.assertContains(response, "Your inventory is ready")

    def test_dashboard_uses_database_totals_and_distinct_locations(self):
        create_device(device_id="RTR-901", location="Chennai")
        create_device(
            device_id="RTR-902",
            device_name="Offline Router",
            ip_address="192.0.2.12",
            status=Device.Status.OFFLINE,
            location="Chennai",
        )
        create_device(
            device_id="SWT-903",
            device_name="Office Switch",
            device_type=Device.DeviceType.SWITCH,
            ip_address="192.0.2.13",
            location="Mumbai",
        )

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.context["total_devices"], 3)
        self.assertEqual(response.context["online_devices"], 2)
        self.assertEqual(response.context["offline_devices"], 1)
        self.assertEqual(response.context["location_count"], 2)
        self.assertContains(response, "Office Switch")


class DeviceInventoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_device(
            device_id="RTR-901",
            device_name="Chennai Core Router",
            ip_address="192.0.2.21",
            location="Chennai",
        )
        create_device(
            device_id="SWT-902",
            device_name="Bengaluru Floor Switch",
            device_type=Device.DeviceType.SWITCH,
            ip_address="192.0.2.22",
            location="Bengaluru",
        )
        create_device(
            device_id="SRV-903",
            device_name="Mumbai Database Server",
            device_type=Device.DeviceType.SERVER,
            ip_address="192.0.2.23",
            status=Device.Status.OFFLINE,
            location="Mumbai",
        )

    def test_inventory_displays_device_fields_and_add_link(self):
        response = self.client.get(reverse("device_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["devices"]), 3)
        for value in ("RTR-901", "Chennai Core Router", "192.0.2.21", "Chennai"):
            self.assertContains(response, value)
        self.assertContains(response, reverse("admin:devices_device_add"))

    def test_search_matches_id_name_ip_and_location(self):
        searches = {
            "RTR-901": "RTR-901",
            "floor switch": "SWT-902",
            "192.0.2.23": "SRV-903",
            "Mumbai": "SRV-903",
        }
        for term, expected_id in searches.items():
            with self.subTest(term=term):
                response = self.client.get(reverse("device_list"), {"search": term})
                self.assertEqual(
                    [device.device_id for device in response.context["devices"]],
                    [expected_id],
                )

    def test_type_status_and_combined_filters(self):
        response = self.client.get(
            reverse("device_list"),
            {"device_type": Device.DeviceType.SERVER, "status": Device.Status.OFFLINE},
        )

        self.assertEqual(
            [device.device_id for device in response.context["devices"]], ["SRV-903"]
        )
        self.assertEqual(response.context["selected_type"], Device.DeviceType.SERVER)
        self.assertEqual(response.context["selected_status"], Device.Status.OFFLINE)

    def test_invalid_filter_values_are_ignored_and_empty_state_is_shown(self):
        response = self.client.get(
            reverse("device_list"),
            {"device_type": "Unknown", "status": "Unknown", "search": "no-device"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["devices"]), [])
        self.assertEqual(response.context["selected_type"], "")
        self.assertEqual(response.context["selected_status"], "")
        self.assertContains(response, "No matching devices")


class EmptyDeviceInventoryTests(TestCase):
    def test_inventory_shows_empty_state_before_devices_are_added(self):
        response = self.client.get(reverse("device_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["devices"]), [])
        self.assertContains(response, "No devices yet")
        self.assertContains(response, reverse("admin:devices_device_add"))


class SeedDevicesCommandTests(TestCase):
    def test_seed_command_is_repeatable_and_creates_expected_totals(self):
        first_output = StringIO()
        second_output = StringIO()

        call_command("seed_devices", stdout=first_output)
        call_command("seed_devices", stdout=second_output)

        self.assertIn("Created: 15; existing: 0; current total: 15", first_output.getvalue())
        self.assertIn("Created: 0; existing: 15; current total: 15", second_output.getvalue())
        self.assertEqual(Device.objects.count(), 15)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertEqual(Device.objects.values("location").distinct().count(), 5)
        for device_type in Device.DeviceType.values:
            self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)

    def test_seed_preserves_existing_learner_record(self):
        existing = create_device(
            device_id="RTR-301",
            device_name="Learner-owned router",
            ip_address="192.0.2.99",
            status=Device.Status.OFFLINE,
            location="Wellington",
        )
        output = StringIO()

        call_command("seed_devices", stdout=output)

        existing.refresh_from_db()
        self.assertEqual(existing.device_name, "Learner-owned router")
        self.assertEqual(existing.ip_address, "192.0.2.99")
        self.assertEqual(existing.status, Device.Status.OFFLINE)
        self.assertEqual(existing.location, "Wellington")
        self.assertIn("Created: 14; existing: 1; current total: 15", output.getvalue())
