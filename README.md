# COA Coursework Project

Simple 4-bit mini-CPU GUI backed by an ESP32-C3 Super Mini wired to a physical 1-bit full adder. The ESP32 reuses the single 1-bit adder four times to do 4-bit addition (`0..15`), and the Python app sends commands over serial and shows the bit-by-bit trace.

## Files

- `sketch_oct23a.ino.txt` - ESP32 Arduino sketch (rename to `.ino` or paste into Arduino IDE to flash)
- `CPU_GUI.py` - Tkinter GUI for running instructions, tracing hardware `ADD`, and running tests
- `mini_cpu_tests.csv` - exported test run of all 256 input pairs (0+0 to 15+15, all passing)

## Wiring (ESP32-C3 Super Mini)

```
GPIO0 -> A
GPIO1 -> B
GPIO6 -> Carry-in
GPIO3 -> Sum (input)
GPIO5 -> Carry-out (input)
```

## Running it

1. Flash `sketch_oct23a.ino.txt` onto the ESP32-C3. Close Serial Monitor after uploading.
2. Install pyserial and start the GUI:

```bash
pip install pyserial
python CPU_GUI.py
```

3. Pick the COM port (115200 baud) and hit Connect.

## Notes

- Only `ADD` runs on the physical adder circuit (operands 0 to 15). `SUB`, `MUL`, `DIV`, `AND`, `OR`, and `XOR` are just computed in Python.
- Instruction editor supports `LOAD`, `MOV`, `ADD`, `SUB`, `MUL`, `DIV`, `AND`, `OR`, `XOR`, `JMP` (0-based line index), and `HALT` across registers `R0`-`R3`.
- Serial commands if testing manually at 115200 baud: `PING`, `ADD a b`, `TRACE a b`.

## Contributors

- [@himanshu98jha](https://github.com/himanshu98jha)
- [@subhambansal0601](https://github.com/subhambansal0601)
- [@vvadithya](https://github.com/vvadithya)
