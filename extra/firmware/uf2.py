"""Package a contiguous Pico SDK RP2040 flash binary as UF2 and verify every block."""
from pathlib import Path
import math,struct,zlib,hashlib,sys
def bits(x,n):return int(f'{x:0{n}b}'[::-1],2)
def package(source,target):
    binary=Path(source).read_bytes()
    assert 264<=len(binary)<=2*1024*1024
    checksum=bits(zlib.crc32(bytes(bits(b,8) for b in binary[:252]))^0xffffffff,32)
    assert checksum==struct.unpack_from('<I',binary,252)[0],'boot2 checksum'
    sp,pc=struct.unpack_from('<2I',binary,256)
    assert 0x20000000<=sp<=0x20042000 and 0x10000100<=pc<0x10000000+len(binary) and pc&1
    n=math.ceil(len(binary)/256)
    with Path(target).open('wb') as f:
        for i in range(n):
            data=binary[i*256:(i+1)*256].ljust(256,b'\0')
            f.write(struct.pack('<8I',0x0a324655,0x9e5d5157,0x2000,0x10000000+i*256,256,i,n,0xe48bff56))
            f.write(data+b'\0'*220+struct.pack('<I',0x0ab16f30))
    buf=Path(target).read_bytes()
    assert len(buf)==n*512
    merged=bytearray()
    for i in range(n):
        block=buf[512*i:512*i+512]
        assert struct.unpack_from('<8I',block)==(0x0a324655,0x9e5d5157,0x2000,0x10000000+256*i,256,i,n,0xe48bff56)
        assert block[508:]==bytes.fromhex('306fb10a')
        merged.extend(block[32:288])
    assert binary==merged[:len(binary)]
    print(n,'UF2 blocks, RP2040 family, startup CRC, vector table and readback passed')
    print(hashlib.sha256(buf).hexdigest(),Path(target).name)
if __name__=='__main__':package(*sys.argv[1:])
