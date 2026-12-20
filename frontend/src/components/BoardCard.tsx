export function BoardCard({ name, note }: { name: string; note: string }) {
  return (
    <article className="board-card">
      <span className="board-card__mono" aria-hidden>
        {name[0]}
      </span>
      <div>
        <h3 className="board-card__name">{name}</h3>
        <p className="board-card__note">{note}</p>
      </div>
    </article>
  )
}
