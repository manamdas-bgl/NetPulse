from django.core.management.base import BaseCommand

from devices.models import Device

DEVICES = (
    ("RTR-301", "Chennai-Core-Router", "Router", "10.10.1.1", "Online", "Chennai"),
    ("RTR-302", "Bengaluru-Branch-Router", "Router", "10.10.1.2", "Online", "Bengaluru"),
    ("RTR-303", "Hyderabad-Edge-Router", "Router", "10.10.1.3", "Online", "Hyderabad"),
    ("RTR-304", "Coimbatore-Office-Router", "Router", "10.10.1.4", "Online", "Coimbatore"),
    ("RTR-305", "Mumbai-Warehouse-Router", "Router", "10.10.1.5", "Offline", "Mumbai"),
    ("SWT-306", "Chennai-Access-Switch", "Switch", "10.10.2.1", "Online", "Chennai"),
    ("SWT-307", "Bengaluru-Floor-Switch", "Switch", "10.10.2.2", "Online", "Bengaluru"),
    ("SWT-308", "Hyderabad-Lab-Switch", "Switch", "10.10.2.3", "Online", "Hyderabad"),
    ("SWT-309", "Coimbatore-Branch-Switch", "Switch", "10.10.2.4", "Online", "Coimbatore"),
    ("SWT-310", "Mumbai-Distribution-Switch", "Switch", "10.10.2.5", "Offline", "Mumbai"),
    ("SRV-311", "Chennai-App-Server", "Server", "10.10.3.1", "Online", "Chennai"),
    ("SRV-312", "Bengaluru-Database-Server", "Server", "10.10.3.2", "Online", "Bengaluru"),
    ("SRV-313", "Hyderabad-Backup-Server", "Server", "10.10.3.3", "Online", "Hyderabad"),
    ("SRV-314", "Coimbatore-File-Server", "Server", "10.10.3.4", "Offline", "Coimbatore"),
    ("SRV-315", "Mumbai-Monitoring-Server", "Server", "10.10.3.5", "Offline", "Mumbai"),
)


class Command(BaseCommand):
    help = "Add the repeatable 15-device NetPulse demo inventory."

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0
        for device_id, name, device_type, ip, status, location in DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    "device_name": name,
                    "device_type": device_type,
                    "ip_address": ip,
                    "status": status,
                    "location": location,
                },
            )
            if created:
                created_count += 1
            else:
                existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Created: {created_count}; existing: {existing_count}; "
                f"current total: {Device.objects.count()}."
            )
        )
