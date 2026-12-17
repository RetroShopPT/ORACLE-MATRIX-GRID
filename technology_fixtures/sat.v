module sat(input [7:0] a,b,output [7:0] s,w);
 wire [8:0] n={1'b0,a}+{1'b0,b};
 assign s=n[8]?8'hff:n[7:0];
 assign w=n[7:0];
endmodule
module sat_tb;
 reg [7:0] a,b; wire [7:0] s,w; integer i,j,n;
 sat dut(a,b,s,w);
 initial begin
 for(i=0;i<256;i=i+1)for(j=0;j<256;j=j+1)begin
 a=i;b=j;n=i+j;#1;
 if(s !== (n>255?255:n) || w !== (n%256)) $fatal(1,"Mismatch");
 end
 $display("Verilog PASS 65536");$finish;
 end
endmodule
