# GenAItext: user manual

GenAItext is a guide to Moroccan heritage. It tells the story of places, helps you choose, checks a
claim, plans a visit and compares two places, following one journey:
**Tangier → Chefchaouen → Fez → Rabat-Salé → El Jadida → Marrakesh**.

## 1. Getting started

1. The person running the test starts the guide on their computer.
2. Open **http://localhost:8000/** in your browser (Chrome, Edge or Firefox).
3. The map is at **http://localhost:8000/map.html** ("Map" link at the top of the page).

The first question takes a few seconds longer while the guide gets ready.

## 2. Asking a question

Type your question in the box at the bottom, then click **Send** (or press Enter; Shift + Enter for a
new line). One question at a time.

Under each answer: the agent that answered, the city, and the **sources** (links you can open to check).

## 3. The 4 languages

Choose **Français, English, Español or العربية** at the top right. Arabic shows the page right to left.
You can write in any of these languages: the guide detects the language of your question. Text quoted
from the guide stays **in French** (the language of the guide's cards).

## 4. What each kind of question gives you

| You ask for… | Example | You get |
|---|---|---|
| a story | "Tell me the story of the Tangier medina" | a 6-part story, with its sources |
| a list | "What should we see in Chefchaouen with children?" | the places of that city that match, each with a reason |
| a claim checked | "Is it true that the Koutoubia was a model for other minarets?" | true / false / legend / debated / not in my sources, with the guide's sentences quoted |
| a plan | "What can I visit in two days in El Jadida?" | stops in journey order, split by day, with practical details quoted |
| a comparison | "Majorelle Garden or the Menara for a walk?" | the two places side by side, the guide's text quoted; you decide |
| something off topic | "What's the weather in London?" | a message reminding you what the guide can do |

**Continue the journey.** After a story, the guide shows the sentence that leads to the next place and a
**"Continue the journey →"** button. The button writes the next question in the box; it is only sent if
you click Send.

## 5. The map

- The guide's 42 places, one colour per city, and the journey line from Tangier to Marrakesh.
- Click a dot: name, short description, **"Ask about it"** (opens the chat with a question already typed,
  not sent) and **"Next stop"** (moves the map to the next place).
- On the left, click a city to see its places in journey order.
- The button at the top right of the map shows or hides a city or the journey line.

## 6. Rating an answer

Under each answer: click 1 to 5 stars, add a comment if you like, then **"Send feedback"**. A "Thank you"
message appears. You can change your rating: the last one replaces the previous one.

## 7. What the guide cannot do

- It only knows **6 cities and 42 places**. For any other place, it says so instead of making it up.
- It has **no live prices or opening hours**: they come from the cards, with the date they were checked.
  **Check on site** before you go.
- It compares **two places** at a time, not two cities.
- It does not remember the conversation: each question is handled on its own.
- The map needs an internet connection.

## 8. Privacy: what is stored

- **Your questions** are stored on the computer running the guide (a log used to analyse routing),
  without the answers. They are only sent to the AI service that produces the answers (Groq).
- **Your ratings**: a random number, the agent, the city, the rating and your comment. **Not** the question
  text, **not** your IP address, no name or account.
- Please don't write personal information in your questions or comments.
