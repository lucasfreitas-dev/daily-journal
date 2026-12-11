# O Matinal — WireGuard tunnel from the hEX to the VPS.
# Replace <VPS_PUBLIC_IP> and <VPS_PUBLIC_KEY>, then paste into the RouterOS terminal.

/interface wireguard add name=wg-vps listen-port=13231 comment="O Matinal"
/ip address add address=10.88.0.2/24 interface=wg-vps comment="O Matinal"
/interface wireguard peers add interface=wg-vps name=vps public-key="<VPS_PUBLIC_KEY>" \
    endpoint-address=<VPS_PUBLIC_IP> endpoint-port=51820 \
    allowed-address=10.88.0.1/32 persistent-keepalive=25s comment="O Matinal"

# Firewall: the VPS may reach ONLY the printer's IPP port. Nothing else in the LAN, and
# nothing on the router itself (the defconf "drop all not coming from LAN" input rule covers that).
# Both rules go to the very top of the filter list.
{
  :local first [:pick [/ip firewall filter find where dynamic=no] 0]
  /ip firewall filter add chain=forward in-interface=wg-vps dst-address=192.168.88.30 protocol=tcp \
      dst-port=631 action=accept comment="O Matinal: VPS -> printer IPP" place-before=$first
  /ip firewall filter add chain=forward in-interface=wg-vps action=drop \
      comment="O Matinal: block VPS elsewhere" place-before=$first
}

# Make jobs look local to the printer (some HP firmwares refuse IPP from other subnets).
/ip firewall nat add chain=srcnat src-address=10.88.0.1 dst-address=192.168.88.30 action=masquerade \
    comment="O Matinal: VPS -> printer"

# Show the hEX public key (put it in the VPS wg0.conf):
/interface wireguard print
