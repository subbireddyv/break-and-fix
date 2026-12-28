# Technical words in simple English

| Word | What it means here |
|---|---|
| Agent | A program that asks an AI model what to check next, runs the check and gives the result back, until the model answers |
| Baseline | Something simple to compare with. Here it is a program with fixed rules and no AI |
| Cause | What is really wrong, for example a service that is short of memory |
| Confidence | How sure the agent says it is: high, medium or low. It can be sure and wrong |
| Connection pool | A fixed number of open database connections that a service shares. When all are in use, the next request has to wait |
| Consumer, or reader | The part of a service that reads messages from Kafka |
| Container | A closed box in which one program runs with everything it needs |
| Evidence | Text that the agent copies from the data to support its answer. The program checks that the text is really there |
| Heap | The memory in which a Java program keeps its data |
| Kafka | The system that passes messages from one service to the next and keeps them until they are read |
| Lock, in the database | A row or table is reserved for one job, and other jobs have to wait |
| Locked test | The agent, the rules and the order of the runs were fixed before the first run, so nobody could adjust them to the results |
| Log | Lines of text in which a service writes what it did |
| Metric | A number that is measured again and again, for example the response time |
| Outbox | A table with messages that still have to be sent. Data and message are saved together, so no message is lost |
| Service | One of the three programs of the store: `orders`, `inventory` or `payments` |
| Trace | The way of one order through all services, with the time of each step |

[architecture.md](architecture.md) shows how these parts work together.
