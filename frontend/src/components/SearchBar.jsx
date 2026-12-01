import { Icon } from './Icon';

/** Строка поиска на странице (колоды, карточки, каталог, админка). onChange получает текст, а не событие. */
export function SearchBar({ value, onChange, placeholder, label }) {
  return (
    <div className="searchbar">
      <Icon name="search" />
      <input
        type="search"
        value={value}
        placeholder={placeholder}
        aria-label={label ?? placeholder}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  );
}
