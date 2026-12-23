const EMERGENCY_NUMBERS = [
  { number: "141", service: "SAMU" },
  { number: "15", service: "Protection civile" },
];

// TODO (sprint 2) : écran de conversation.
// TODO (sprint 3) : voix, localisation, arabe et darija (droite à gauche).
export default function App() {
  return (
    <main>
      <h1>NLP</h1>
      <p>Assistant conversationnel de premiers secours</p>
      <h2>Numéros d'urgence</h2>
      <ul>
        {EMERGENCY_NUMBERS.map(({ number, service }) => (
          <li key={number}>
            <a href={`tel:${number}`}>
              <strong dir="ltr">{number}</strong>
              <span>{service}</span>
            </a>
          </li>
        ))}
      </ul>
    </main>
  );
}
