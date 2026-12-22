"""The Wi-Fi network name next to the session link: found by itself, or typed by an admin."""

from types import SimpleNamespace

import pytest
from django.urls import reverse

from apps.accounts.models import SystemSettings
from apps.core import lan
from apps.delivery import services

pytestmark = pytest.mark.django_db

# Windows in Ukrainian: only GUID and SSID keep their names. The second adapter is not connected.
NETSH = """
    Ім'я                   : Wi-Fi
    Опис                   : Intel(R) Wi-Fi 7
    GUID                   : 6e928a64-67f5-46c0-aabc-ebe068badef2
    Стан                   : підключено
    SSID                   : School: room 12
    AP BSSID               : 14:4d:67:9a:67:68
    Profile                : Some profile

    Ім'я                   : Wi-Fi 2
    GUID                   : 11111111-67f5-46c0-aabc-ebe068badef2
    Стан                   : відключено
"""


def adapter(guid, ip):
    return SimpleNamespace(name=guid, nice_name="x", ips=[SimpleNamespace(ip=ip, is_IPv4=True)])


@pytest.fixture
def on_wifi(monkeypatch):
    calls = []
    monkeypatch.setattr(lan, "_netsh_interfaces", lambda: calls.append(1) or NETSH)
    monkeypatch.setattr(
        lan.ifaddr,
        "get_adapters",
        lambda: [
            adapter("{6E928A64-67F5-46C0-AABC-EBE068BADEF2}", "192.168.1.4"),
            adapter("{22222222-67F5-46C0-AABC-EBE068BADEF2}", "192.168.7.7"),  # a cable
        ],
    )
    return calls


def share(client, sitting, query=""):
    response = client.get(reverse("delivery:share", args=[sitting.pk]) + query)
    return response.content.decode()


def test_the_name_belongs_to_the_adapter_of_the_address(on_wifi):
    assert lan.wifi_name("192.168.1.4") == "School: room 12"
    assert lan.wifi_name("192.168.7.7") == ""  # students cannot join a cable
    assert lan.wifi_name("10.0.0.1") == "" and lan.wifi_name("") == ""
    assert len(on_wifi) == 1  # asked once, then remembered for a while


def test_a_name_the_console_cannot_spell_is_not_shown():
    guid = "GUID : 6e928a64\n"
    assert lan._parse_wifi(guid + "SSID : ????? 5") == {}
    assert lan._parse_wifi(guid + "SSID : Caf\ufffd") == {}
    assert lan._parse_wifi(guid + "SSID : ") == {}


@pytest.mark.parametrize("query", ["", "?present=1"])
def test_the_session_page_and_presentation_mode_show_the_network(
    client, teacher, sitting, on_wifi, query
):
    client.force_login(teacher)
    html = share(client, sitting, query)
    assert "First connect to the Wi-Fi network" in html
    assert "<strong>School: room 12</strong>" in html
    assert html.index("School: room 12") < html.index("big-url")  # before the link


def test_the_name_follows_the_chosen_address(client, teacher, sitting, on_wifi):
    client.force_login(teacher)
    assert "School: room 12" not in share(client, sitting, "?ip=192.168.7.7")


def test_a_typed_name_wins_and_is_escaped(client, teacher, admin_user, sitting, on_wifi):
    client.force_login(admin_user)
    client.post(reverse("manage:settings"), {"network_name": "  Lab <5>  "})
    assert SystemSettings.load().network_name == "Lab <5>"
    client.force_login(teacher)
    html = share(client, sitting)
    assert "<strong>Lab &lt;5&gt;</strong>" in html and "School: room 12" not in html


def test_an_unknown_network_is_only_a_hint_for_admins(client, teacher, admin_user, sitting):
    client.force_login(teacher)
    html = share(client, sitting)
    assert "Wi-Fi" not in html
    client.force_login(admin_user)
    assert "The Wi-Fi network name is not known." in share(client, sitting)
    assert "Wi-Fi" not in share(client, sitting, "?present=1")


def test_a_closed_session_shows_no_network(client, teacher, sitting, on_wifi):
    services.close_sitting(sitting)
    client.force_login(teacher)
    assert "School: room 12" not in share(client, sitting) and not on_wifi
