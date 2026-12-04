from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from .models import Device


def dashboard(request: HttpRequest) -> HttpResponse:
    return render(
        request,
        "devices/dashboard.html",
        {
            "total_devices": Device.objects.count(),
            "online_devices": Device.objects.filter(
                status=Device.Status.ONLINE
            ).count(),
            "offline_devices": Device.objects.filter(
                status=Device.Status.OFFLINE
            ).count(),
            "location_count": (
                Device.objects.order_by().values("location").distinct().count()
            ),
            "recent_devices": Device.objects.order_by("-created_at", "device_id")[:5],
        },
    )


def device_list(request: HttpRequest) -> HttpResponse:
    search = request.GET.get("search", "").strip()[:100]
    device_type = request.GET.get("device_type", "")
    status = request.GET.get("status", "")

    devices = Device.objects.all()
    if search:
        devices = devices.filter(
            Q(device_id__icontains=search)
            | Q(device_name__icontains=search)
            | Q(ip_address__icontains=search)
            | Q(location__icontains=search)
        )
    if device_type in Device.DeviceType.values:
        devices = devices.filter(device_type=device_type)
    else:
        device_type = ""
    if status in Device.Status.values:
        devices = devices.filter(status=status)
    else:
        status = ""

    return render(
        request,
        "devices/device_list.html",
        {
            "devices": devices,
            "search": search,
            "selected_type": device_type,
            "selected_status": status,
            "device_types": Device.DeviceType.choices,
            "statuses": Device.Status.choices,
            "total_devices": Device.objects.count(),
        },
    )
