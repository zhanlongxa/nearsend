import ipaddress
import os
import socket


def is_good_lan_ip(ip_text):
    try:
        ip_obj = ipaddress.ip_address(ip_text)
    except ValueError:
        return False

    if ip_obj.version != 4:
        return False
    if ip_obj.is_loopback or ip_obj.is_link_local:
        return False
    if ip_obj in ipaddress.ip_network("198.18.0.0/15"):
        return False
    return ip_obj.is_private


def guess_lan_ip():
    manual_ip = os.getenv("APP_LAN_IP", "").strip()
    if manual_ip:
        return manual_ip

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        if is_good_lan_ip(ip):
            return ip
    except OSError:
        pass

    candidates = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_DGRAM):
            candidates.add(info[4][0])
    except OSError:
        pass

    for ip in sorted(candidates):
        if is_good_lan_ip(ip):
            return ip

    return "127.0.0.1"
