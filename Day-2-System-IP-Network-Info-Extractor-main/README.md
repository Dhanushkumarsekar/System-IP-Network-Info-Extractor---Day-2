# 🔍 System IP & Network Info Extractor – Day 2

A simple and powerful **command-line network information extractor** that shows your system’s **public IP, DNS servers, default gateway, and Wi-Fi SSID** in one click.  
Perfect for students, cybersecurity learners, and quick debugging.

---

## 🚀 Features
- Fetches **Public IP**
- Detects **Wi-Fi SSID**
- Displays **Default Gateway**
- Reads **DNS Servers**
- Clean and readable output
- Fully CLI-based

---

## 📦 Installation
Run the script:

```bash
python network.py
```

---

## 🖥 Example Output

```
Public IP: 106.192.167.225
Connected Wi-Fi SSID: (not detected)

Default Gateway(s):
  (none found)

DNS Servers:
  - 10.92.43.119
  - 10.92.43.119
```

---

## 📁 File Structure

```
📂 Day67_Network_Extractor
 ├── network_info.py
 └── README.md
```

---

## 🧠 How It Works
- Public IP is fetched using a web request.
- Wi-Fi SSID is extracted from system commands.
- DNS servers and default gateways are pulled using Python’s built-in libraries.

---

## 📝 Notes
- Works on **Windows, Mac, and Linux**.
- Some corporate networks may hide Wi-Fi SSID or gateway.
- Requires Python 3.8+

---

