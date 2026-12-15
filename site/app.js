// Nút copy cho khối code
document.querySelectorAll('.codehilite').forEach(block => {
  const btn = document.createElement('button');
  btn.className = 'copy-btn';
  btn.textContent = 'Copy';
  btn.onclick = async () => {
    const text = block.querySelector('pre').innerText;
    try { await navigator.clipboard.writeText(text); } catch {
      const ta = Object.assign(document.createElement('textarea'), { value: text });
      document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove();
    }
    btn.textContent = 'Đã copy'; btn.classList.add('done');
    setTimeout(() => { btn.textContent = 'Copy'; btn.classList.remove('done'); }, 1500);
  };
  block.appendChild(btn);
});

// Đánh dấu mục đang đọc trong mục lục
const tocLinks = [...document.querySelectorAll('.toc a')];
const targets = tocLinks.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1)))).filter(Boolean);
if (targets.length) {
  const setActive = () => {
    const y = window.scrollY + 120;
    let current = targets[0];
    for (const t of targets) if (t.offsetTop <= y) current = t;
    tocLinks.forEach(a => a.classList.toggle('active', decodeURIComponent(a.hash.slice(1)) === current.id));
  };
  addEventListener('scroll', setActive, { passive: true });
  setActive();
}

// Đổi giao diện sáng / tối (ghi nhớ lựa chọn)
document.getElementById('themeBtn').onclick = () => {
  const root = document.documentElement;
  const dark = root.classList.contains('dark') ||
    (!root.classList.contains('light') && matchMedia('(prefers-color-scheme: dark)').matches);
  root.classList.remove('dark', 'light');
  root.classList.add(dark ? 'light' : 'dark');
  try { localStorage.setItem('theme', dark ? 'light' : 'dark'); } catch {}
};

// Đóng menu trên mobile khi chọn mục
document.querySelectorAll('.sidebar a').forEach(a => a.addEventListener('click', () => document.body.classList.remove('nav-open')));
