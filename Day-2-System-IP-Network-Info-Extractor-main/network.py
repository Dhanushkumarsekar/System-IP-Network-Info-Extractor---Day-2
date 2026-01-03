#!/usr/bin/env python3
"""
netinfo.py - Day 67: System IP & Network Info Extractor (CLI)

Features:
 - Local IP addresses per interface
 - Public IP (via HTTPS lookup)
 - Connected Wi-Fi SSID (best-effort)
 - DNS servers
 - Default gateway(s)
 - Active/listening ports (uses psutil if installed; falls back to system commands)
 - JSON output option

Works on Windows, Linux, macOS (best-effort).
"""
from __future__ import annotations
import argparse
import json
import platform
import re
import socket
import subprocess
import sys
import urllib.request
from typing import Dict, List, Optional, Tuple

# Optional imports
try:
    import psutil
except Exception:
    psutil = None

try:
    from shutil import which
except Exception:
    which = None

# Optional color output if colorama installed
USE_COLOR = False
try:
    import colorama
    colorama.init()
    USE_COLOR = True
except Exception:
    USE_COLOR = False

def c(s: str, code: str) -> str:
    if not USE_COLOR:
        return s
    return f"{code}{s}{colorama.Style.RESET_ALL}"

def info(s: str) -> str:
    return c(s, colorama.Fore.CYAN) if USE_COLOR else s

def warn(s: str) -> str:
    return c(s, colorama.Fore.YELLOW) if USE_COLOR else s

def error(s: str) -> str:
    return c(s, colorama.Fore.RED) if USE_COLOR else s

# ---------------------------
# Public IP
# ---------------------------
def get_public_ip(timeout: float = 3.0) -> Optional[str]:
    services = [
        "https://api.ipify.org",
        "https://ifconfig.me/ip",
        "https://checkip.amazonaws.com/"
    ]
    for url in services:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "netinfo/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read().decode().strip()
                if text and re.match(r"^[0-9a-fA-F:.]+$", text):
                    return text
        except Exception:
            continue
    return None

# ---------------------------
# Local IPs and interfaces
# ---------------------------
def get_local_ips() -> Dict[str, List[str]]:
    """Return dict: interface -> list of IPs (IPv4 preferred). Try psutil, else fallback to socket calls."""
    result = {}
    if psutil:
        try:
            addrs = psutil.net_if_addrs()
            for ifname, addrlist in addrs.items():
                ips = []
                for addr in addrlist:
                    if addr.family == socket.AF_INET:
                        ips.append(addr.address)
                if ips:
                    result[ifname] = ips
        except Exception:
            pass

    if not result:
        # Fallback: use gethostbyname_ex and some common interface names
        try:
            hostname = socket.gethostname()
            hostips = socket.gethostbyname_ex(hostname)[2]
            if hostips:
                result["host_resolved"] = hostips
        except Exception:
            pass

        # Try parsing `ip addr` or `ipconfig`
        system = platform.system()
        try:
            if system == "Linux" and which and which("ip"):
                out = subprocess.check_output(["ip", "-o", "-4", "addr", "show"], text=True)
                # lines like: "2: enp3s0    inet 192.168.1.55/24 ..."
                for line in out.splitlines():
                    parts = line.split()
                    ifname = parts[1]
                    for token in parts:
                        if re.match(r"\d+\.\d+\.\d+\.\d+/\d+", token):
                            ip = token.split("/")[0]
                            result.setdefault(ifname, []).append(ip)
            elif system == "Windows":
                out = subprocess.check_output(["ipconfig"], text=True, errors="ignore")
                current_iface = None
                for line in out.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    m_iface = re.match(r"^[A-Za-z0-9].*:$", line)
                    if m_iface:
                        current_iface = line
                    m_ip = re.search(r"IPv4 Address[.\s]*:\s*([\d.]+)", line)
                    if m_ip and current_iface:
                        result.setdefault(current_iface, []).append(m_ip.group(1))
        except Exception:
            pass

    return result

# ---------------------------
# DNS servers & Default Gateway
# ---------------------------
def get_dns_servers() -> List[str]:
    system = platform.system()
    dns = []
    try:
        if system == "Windows":
            out = subprocess.check_output(["nslookup"], input="\n", text=True, stderr=subprocess.DEVNULL)
            # nslookup prints defaults; not ideal. Instead parse ipconfig /all
            out = subprocess.check_output(["ipconfig", "/all"], text=True, errors="ignore")
            for line in out.splitlines():
                if "DNS Servers" in line:
                    # maybe "   DNS Servers . . . . . . . . . . . : 8.8.8.8"
                    parts = line.split(":", 1)
                    if len(parts) == 2:
                        dns.append(parts[1].strip())
                elif re.match(r"\s+\d+\.\d+\.\d+\.\d+", line):
                    # continuation lines
                    dns.append(line.strip())
        else:
            # Linux / macOS
            try:
                with open("/etc/resolv.conf", "r") as f:
                    for ln in f:
                        ln = ln.strip()
                        if ln.startswith("nameserver"):
                            parts = ln.split()
                            if len(parts) >= 2:
                                dns.append(parts[1])
            except Exception:
                pass
            # fallback to systemd-resolve on some systems
            if not dns:
                try:
                    out = subprocess.check_output(["systemd-resolve", "--status"], text=True, stderr=subprocess.DEVNULL)
                    for line in out.splitlines():
                        if "DNS Servers" in line:
                            m = re.search(r"DNS Servers:\s*(.*)", line)
                            if m:
                                dns.append(m.group(1).strip())
                except Exception:
                    pass
    except Exception:
        pass
    return dns

def get_default_gateways() -> List[str]:
    system = platform.system()
    gws = []
    try:
        if system == "Windows":
            out = subprocess.check_output(["ipconfig"], text=True, errors="ignore")
            for line in out.splitlines():
                m = re.search(r"Default Gateway[.\s]*:\s*([\d.]+)", line)
                if m:
                    gws.append(m.group(1))
        else:
            # Linux / macOS
            if which and which("ip"):
                out = subprocess.check_output(["ip", "route", "show", "default"], text=True, stderr=subprocess.DEVNULL)
                for line in out.splitlines():
                    m = re.search(r"default via ([0-9.]+)", line)
                    if m:
                        gws.append(m.group(1))
            else:
                # try `route -n`
                try:
                    out = subprocess.check_output(["route", "-n"], text=True, stderr=subprocess.DEVNULL)
                    for line in out.splitlines():
                        parts = line.split()
                        if len(parts) >= 2 and parts[0] == "0.0.0.0":
                            gws.append(parts[1])
                except Exception:
                    pass
    except Exception:
        pass
    return gws

# ---------------------------
# Wi-Fi SSID detection
# ---------------------------
def get_wifi_ssid() -> Optional[str]:
    system = platform.system()
    try:
        if system == "Windows":
            # netsh wlan show interfaces
            out = subprocess.check_output(["netsh", "wlan", "show", "interfaces"], text=True, stderr=subprocess.DEVNULL)
            m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.MULTILINE)
            if m:
                return m.group(1).strip()
        elif system == "Linux":
            # Try iwgetid
            if which and which("iwgetid"):
                out = subprocess.check_output(["iwgetid", "-r"], text=True, stderr=subprocess.DEVNULL).strip()
                if out:
                    return out
            # try nmcli
            if which and which("nmcli"):
                out = subprocess.check_output(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"], text=True, stderr=subprocess.DEVNULL)
                for line in out.splitlines():
                    if line.startswith("yes:"):
                        return line.split(":", 1)[1]
        elif system == "Darwin":
            # macOS: airport
            airport = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport"
            if which and which(airport):
                out = subprocess.check_output([airport, "-I"], text=True, stderr=subprocess.DEVNULL)
                m = re.search(r"^\s*SSID:\s*(.+)$", out, re.MULTILINE)
                if m:
                    return m.group(1).strip()
            # fallback: networksetup
            if which and which("networksetup"):
                try:
                    out = subprocess.check_output(["/usr/sbin/networksetup", "-getairportnetwork", "en0"], text=True, stderr=subprocess.DEVNULL)
                    m = re.search(r"Current Wi-Fi Network: (.+)", out)
                    if m:
                        return m.group(1).strip()
                except Exception:
                    pass
    except Exception:
        pass
    return None

# ---------------------------
# Active/listening ports
# ---------------------------
def get_active_ports() -> List[Dict[str, str]]:
    """
    Returns a list of dicts:
      {"fd": "...", "family": "...", "type": "...", "laddr": "ip:port", "raddr": "ip:port or -", "status": "...", "pid": "...", "proc": "..."}
    """
    ports = []
    if psutil:
        try:
            for conn in psutil.net_connections(kind='inet'):
                laddr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ""
                raddr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ""
                proc_name = ""
                try:
                    if conn.pid:
                        proc_name = psutil.Process(conn.pid).name()
                except Exception:
                    proc_name = ""
                ports.append({
                    "fd": str(conn.fd),
                    "family": str(conn.family),
                    "type": str(conn.type),
                    "laddr": laddr,
                    "raddr": raddr or "-",
                    "status": conn.status,
                    "pid": str(conn.pid or "-"),
                    "proc": proc_name
                })
            return sorted(ports, key=lambda x: x["laddr"])
        except Exception:
            pass

    # Fallback to system commands
    system = platform.system()
    try:
        if system == "Windows":
            out = subprocess.check_output(["netstat", "-ano"], text=True, stderr=subprocess.DEVNULL)
            # Parse lines like:
            #  TCP    0.0.0.0:135    0.0.0.0:0    LISTENING    772
            for line in out.splitlines():
                line = line.strip()
                m = re.match(r"^(TCP|UDP)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\d+)$", line)
                if m:
                    proto, laddr, raddr, state, pid = m.groups()
                    proc_name = ""
                    try:
                        if pid.isdigit():
                            proc_name = subprocess.check_output(["tasklist", "/fi", f"PID eq {pid}"], text=True, stderr=subprocess.DEVNULL)
                            # crude parsing: find second line, first column
                            lines = proc_name.splitlines()
                            if len(lines) >= 4:
                                # tasklist formatting varies; just keep whole output snippet
                                proc_name = lines[3].split()[0]
                            else:
                                proc_name = ""
                    except Exception:
                        proc_name = ""
                    ports.append({
                        "fd": "-",
                        "family": proto,
                        "type": "-",
                        "laddr": laddr,
                        "raddr": raddr,
                        "status": state,
                        "pid": pid,
                        "proc": proc_name
                    })
        else:
            # Linux / macOS: try ss, then netstat
            if which and which("ss"):
                out = subprocess.check_output(["ss", "-tunlp"], text=True, stderr=subprocess.DEVNULL)
                # ss output is complex; include lines
                for line in out.splitlines():
                    line = line.strip()
                    if line.startswith("Netid") or not line:
                        continue
                    parts = re.split(r"\s+", line)
                    # best-effort parsing
                    # parts often: Netid State Recv-Q Send-Q Local Address:Port Peer Address:Port Process
                    # We'll keep whole line as laddr field
                    ports.append({"fd": "-", "family": parts[0] if parts else "-", "type": "-", "laddr": " ".join(parts[4:6]) if len(parts) > 5 else line, "raddr": "-", "status": parts[1] if len(parts) > 1 else "-", "pid": "-", "proc": " ".join(parts[6:]) if len(parts) > 6 else "-"})
            else:
                out = subprocess.check_output(["netstat", "-tunlp"], text=True, stderr=subprocess.DEVNULL)
                for line in out.splitlines():
                    line = line.strip()
                    if line.startswith("Proto") or not line:
                        continue
                    parts = re.split(r"\s+", line)
                    if len(parts) >= 7:
                        proto = parts[0]
                        laddr = parts[3]
                        status = parts[5] if proto.upper().startswith("TCP") else "-"
                        pidproc = parts[6]
                        pid = "-"
                        proc_name = "-"
                        m = re.search(r"(\d+)/(.+)", pidproc)
                        if m:
                            pid = m.group(1)
                            proc_name = m.group(2)
                        ports.append({"fd": "-", "family": proto, "type": "-", "laddr": laddr, "raddr": "-", "status": status, "pid": pid, "proc": proc_name})
    except Exception:
        pass

    # de-duplicate and return
    return ports

# ---------------------------
# Pretty printing / JSON output
# ---------------------------
def build_report(selected_iface: Optional[str] = None, include_ports: bool = False) -> Dict:
    report = {}
    report['system'] = platform.platform()
    report['hostname'] = socket.gethostname()
    report['local_ips'] = get_local_ips()
    if selected_iface:
        report['selected_interface'] = selected_iface
        # if the interface exists, limit
        if selected_iface in report['local_ips']:
            report['local_ips'] = {selected_iface: report['local_ips'][selected_iface]}
    report['public_ip'] = get_public_ip()
    report['wifi_ssid'] = get_wifi_ssid()
    report['dns_servers'] = get_dns_servers()
    report['default_gateways'] = get_default_gateways()
    if include_ports:
        report['active_ports'] = get_active_ports()
    return report

def print_report(report: Dict, verbose: bool = False):
    print(info(f"System: {report.get('system')}"))
    print(info(f"Hostname: {report.get('hostname')}"))
    print("-" * 40)
    print(info("Local IPs (by interface):"))
    local = report.get('local_ips', {})
    if not local:
        print("  (none found)")
    else:
        for ifname, ips in local.items():
            print(f"  {c(ifname, colorama.Fore.GREEN) if USE_COLOR else ifname}:")
            for ip in ips:
                print(f"    - {ip}")
    print()
    print(info(f"Public IP: {report.get('public_ip') or warn('(could not determine public IP)')}"))
    print(info(f"Connected Wi-Fi SSID: {report.get('wifi_ssid') or warn('(not detected)')}"))
    print()
    print(info("Default Gateway(s):"))
    gws = report.get('default_gateways') or []
    if not gws:
        print("  (none found)")
    else:
        for gw in gws:
            print(f"  - {gw}")
    print()
    print(info("DNS Servers:"))
    dns = report.get('dns_servers') or []
    if not dns:
        print("  (none found)")
    else:
        for d in dns:
            print(f"  - {d}")
    print()

    if 'active_ports' in report:
        print(info("Active / Listening Ports (best-effort):"))
        ports = report['active_ports']
        if not ports:
            print("  (none found or permission restricted)")
        else:
            # show top lines
            for entry in ports[:200]:
                laddr = entry.get('laddr', '-')
                status = entry.get('status', '-')
                pid = entry.get('pid', '-')
                proc = entry.get('proc', '-')
                proto = entry.get('family', '-')
                print(f"  {proto:6} {laddr:30} {status:12} pid:{pid:6} proc:{proc}")
        print()

# ---------------------------
# Command-line interface
# ---------------------------
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="System IP & Network Info Extractor (Day 67 project)")
    p.add_argument("--interface", "-i", help="Show info for a specific interface (name)")
    p.add_argument("--ports", "-p", action="store_true", help="Include active/listening ports (may require elevated permissions)")
    p.add_argument("--json", "-j", action="store_true", help="Output machine-readable JSON instead of pretty print")
    p.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    return p.parse_args()

def main():
    args = parse_args()
    report = build_report(selected_iface=args.interface, include_ports=args.ports)
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print_report(report, verbose=args.verbose)

if __name__ == "__main__":
    main()
