// Icarus or another Verilog simulator, default 4-context instance.
module replay;
reg clk=0, reset=1, run=0, prog_we=0, data_we=0, in_valid=0, out_ready=0;
reg [8:0] prog_addr;
reg [7:0] data_addr;
reg [31:0] prog_data;
reg [15:0] in_data=0, data_in=0;
wire [15:0] data_out, out_data;
wire [31:0] ins;
wire [8:0] ip;
wire [2:0] tid;
wire out_valid, fault, done, issue, in_ready;
apogee dut(.*);
reg [31:0] rom [0:511];
integer i, f, got, checked=0;
reg ei, ev, er, ed, ef;
reg [2:0] et;
reg [8:0] ep;
reg [31:0] ew;
reg [15:0] eo;
initial begin
  $readmemh("results/pipeline.hex",rom);
  for(i=0;i<512;i=i+1) begin
    prog_we=1; prog_addr=i; prog_data=rom[i];
    data_we=1; data_addr=i;
    #5 clk=1; #5 clk=0;
  end
  prog_we=0; data_we=0; reset=0;
  f=$fopen("results/replay.txt","r");
  if(!f) $fatal(1,"no vectors");
  while(!$feof(f)) begin
    got=$fscanf(f,"%h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                run,in_valid,in_data,out_ready,ei,et,ep,ew,ev,eo,er,ed,ef);
    if(got!=13) $fatal(1,"bad vector");
    #4;
    if({issue,tid,ip,ins,out_valid,out_data,in_ready,done,fault}
       !=={ei,et,ep,ew,ev,eo,er,ed,ef}) $fatal(1,"cycle %0d",checked);
    #1 clk=1; #5 clk=0; checked=checked+1;
  end
  if(!ed || !checked) $fatal(1,"missing completion");
  $display("PASS %0d cycles",checked); $finish;
end
endmodule
