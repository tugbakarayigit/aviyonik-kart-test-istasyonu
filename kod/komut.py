"""Sanal karta tek bir komut gönderir ve yanıtı yazdırır.

Örnekler:
  python3 kod/komut.py KIMLIK
  python3 kod/komut.py OLC_GERILIM TP2
  python3 kod/komut.py SIM_ARIZA 2
"""

import argparse
import socket


def main():
    ap = argparse.ArgumentParser(description="IMU-01 sanal karta komut gönder")
    ap.add_argument("komut", nargs="+", help="ör. KIMLIK veya OLC_GERILIM TP2")
    ap.add_argument("--ip", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5005)
    ap.add_argument("--zaman-asimi", type=float, default=1.0)
    args = ap.parse_args()

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(args.zaman_asimi)
    s.sendto(" ".join(args.komut).encode("ascii"), (args.ip, args.port))
    try:
        veri, _ = s.recvfrom(4096)
        print(veri.decode("utf-8"))
    except socket.timeout:
        print(f"YANIT YOK ({args.zaman_asimi} s zaman aşımı) - kart çalışmıyor olabilir")


if __name__ == "__main__":
    main()
