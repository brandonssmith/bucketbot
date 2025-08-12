all:
	mkdir -p bin
	g++ examples/llv3.cpp src/lidarlite_v3.cpp -I src -I include -o bin/llv3.out
llv3_log:
	mkdir -p bin
	g++ examples/llv3_log.cpp src/lidarlite_v3.cpp -I src -I include -o bin/llv3_log.out
clean:
	rm -rf bin *.o