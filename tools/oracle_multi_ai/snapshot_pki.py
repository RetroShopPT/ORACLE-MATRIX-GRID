#!/usr/bin/env python3
"""Dedicated mutual-TLS PKI. Never print or transfer private keys."""
import argparse, datetime as dt, ipaddress, os
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID,ExtendedKeyUsageOID

def save(path,data,private=False):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600 if private else 0o644),"wb") as f:f.write(data)
def key_new(path):
    k=ec.generate_private_key(ec.SECP256R1())
    save(path,k.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()),True)
    return k
def key_load(path):return serialization.load_pem_private_key(path.read_bytes(),password=None)
def name(cn):return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,cn)])
def issue(pub,subject,issuer,key,ca=False,ip=None,client=False):
    now=dt.datetime.now(dt.timezone.utc)
    b=x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(pub).serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(minutes=5)).not_valid_after(now+dt.timedelta(days=95 if ca else 90)).add_extension(x509.BasicConstraints(ca=ca,path_length=0 if ca else None),critical=True)
    b=b.add_extension(x509.KeyUsage(digital_signature=True,content_commitment=False,key_encipherment=False,data_encipherment=False,key_agreement=False,key_cert_sign=ca,crl_sign=ca,encipher_only=False,decipher_only=False),critical=True)
    b=b.add_extension(x509.SubjectKeyIdentifier.from_public_key(pub),critical=False).add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()),critical=False)
    if not ca:b=b.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH if client else ExtendedKeyUsageOID.SERVER_AUTH]),critical=False)
    if ip:b=b.add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(ip))]),critical=False)
    return b.sign(key,hashes.SHA256())
def pem(c):return c.public_bytes(serialization.Encoding.PEM)
def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=("client-csr","server-init","sign-client"));p.add_argument("--dir",required=True);p.add_argument("--bind");a=p.parse_args();d=Path(a.dir)
    if not d.is_dir():raise ValueError("private_directory_missing")
    if a.action=="client-csr":
        k=key_new(d/"client-key.pem")
        csr=x509.CertificateSigningRequestBuilder().subject_name(name("oracle-snapshot-publisher")).sign(k,hashes.SHA256())
        save(d/"client.csr",pem(csr));print(pem(csr).decode(),end="")
    elif a.action=="server-init":
        ip=ipaddress.ip_address(a.bind)
        if ip not in ipaddress.ip_network("100.64.0.0/10"):raise ValueError("tailnet_ipv4_required")
        k=key_new(d/"ca-key.pem");ca=issue(k.public_key(),name("Oracle Snapshot Transfer CA"),name("Oracle Snapshot Transfer CA"),k,ca=True)
        save(d/"ca.pem",pem(ca));sk=key_new(d/"server-key.pem")
        server=issue(sk.public_key(),name("oracle-snapshot-receiver"),ca.subject,k,ip=str(ip))
        save(d/"server.pem",pem(server));print(pem(ca).decode(),end="")
    else:
        ca=x509.load_pem_x509_certificate((d/"ca.pem").read_bytes());k=key_load(d/"ca-key.pem")
        csr=x509.load_pem_x509_csr((d/"client.csr").read_bytes())
        if not csr.is_signature_valid or csr.subject!=name("oracle-snapshot-publisher") or not isinstance(csr.public_key(),ec.EllipticCurvePublicKey) or not isinstance(csr.public_key().curve,ec.SECP256R1):raise ValueError("invalid_csr")
        cert=issue(csr.public_key(),csr.subject,ca.subject,k,client=True);save(d/"client.pem",pem(cert))
        save(d/"client-sha256.txt",cert.fingerprint(hashes.SHA256()).hex().encode()+b"\n")
        print(pem(cert).decode(),end="")
if __name__=="__main__":main()
