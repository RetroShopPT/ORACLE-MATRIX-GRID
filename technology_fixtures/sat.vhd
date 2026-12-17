library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
entity sat_tb is end;
architecture test of sat_tb is
 function sat(a,b:unsigned(7 downto 0)) return unsigned is
 variable n:unsigned(8 downto 0);
 begin
 n:=resize(a,9)+resize(b,9);
 if n(8)='1' then return to_unsigned(255,8); else return n(7 downto 0); end if;
 end;
begin
 process
 variable a,b:unsigned(7 downto 0);
 variable n,expected:integer;
 begin
 for i in 0 to 255 loop for j in 0 to 255 loop
 a:=to_unsigned(i,8);b:=to_unsigned(j,8);n:=i+j;
 if n>255 then expected:=255; else expected:=n;end if;
 assert to_integer(sat(a,b))=expected severity failure;
 assert to_integer(a+b)=n mod 256 severity failure;
 end loop;end loop;
 report "VHDL PASS 65536" severity note;
 std.env.stop;wait;
 end process;
end;
