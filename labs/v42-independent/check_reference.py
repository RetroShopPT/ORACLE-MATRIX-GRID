import subprocess
actual=subprocess.check_output(["./reference42"],input=b"1 65537 0 1\n2 65535 0 1\n3 32768 0 1\n4 65535 0 4\n5 0 255 1\n6 4 2 2\n7 131071 0 1\n8 17 0 4\n9 0 1 4\n10 511 258 1\n").decode().splitlines()
assert actual==["256","1","1","65295","16777215","12","65535","32","14","258"]
print("C reference: 10/10 boundary cases")