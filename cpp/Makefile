SRC = graph.cpp dinic.cpp edmonds_karp.cpp mcmf_spfa.cpp mcmf_dijkstra.cpp multi.cpp io.cpp
CXX = g++
FLAGS = -std=c++17 -Wall -Wextra

app: main.cpp $(SRC)
	$(CXX) $(FLAGS) -o app main.cpp $(SRC)

test: tests/test_runner.cpp $(SRC)
	$(CXX) $(FLAGS) -o test_runner tests/test_runner.cpp $(SRC)
	./test_runner

clean:
	rm -f app test_runner app.exe test_runner.exe
