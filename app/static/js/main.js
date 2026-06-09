// Insights Frontend Logic

document.addEventListener('DOMContentLoaded', () => {
    // 1. Navbar scroll effect
    const nav = document.querySelector('.nav');
    if (nav) {
        window.addEventListener('scroll', () => {
            if (window.scrollY > 20) {
                nav.style.background = 'rgba(0, 0, 0, 0.8)';
                nav.style.borderBottomColor = 'rgba(255, 255, 255, 0.1)';
            } else {
                nav.style.background = 'rgba(0, 0, 0, 0.6)';
                nav.style.borderBottomColor = 'rgba(255, 255, 255, 0.05)';
            }
        });
    }

    // 2. FAQ Accordion
    const faqItems = document.querySelectorAll('.faq-item');
    faqItems.forEach(item => {
        const question = item.querySelector('.faq-question');
        if (question) {
            question.addEventListener('click', () => {
                const isOpen = item.classList.contains('open');
                // Close all others
                faqItems.forEach(i => i.classList.remove('open'));
                if (!isOpen) {
                    item.classList.add('open');
                }
            });
        }
    });

    // 3. Mark Notification as Read
    const notifItems = document.querySelectorAll('.notification-item.unread');
    notifItems.forEach(item => {
        item.addEventListener('mouseenter', () => {
            if (item.classList.contains('unread')) {
                const id = item.dataset.id;
                if (id) {
                    fetch(`/api/alerts/read/${id}`, { method: 'POST' })
                        .then(() => {
                            item.classList.remove('unread');
                        })
                        .catch(console.error);
                }
            }
        });
    });

    // 4. Trigger Analysis
    const triggerBtns = document.querySelectorAll('.trigger-analysis-btn');
    triggerBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            const id = btn.dataset.id;
            if (id) {
                btn.textContent = 'Starting...';
                btn.disabled = true;
                fetch(`/api/videos/${id}/analyze`, { method: 'POST' })
                    .then(res => res.json())
                    .then(() => {
                        window.location.reload();
                    })
                    .catch(err => {
                        console.error(err);
                        btn.textContent = 'Failed';
                    });
            }
        });
    });

    // 5. Delete/Untrack Channel
    const deleteBtns = document.querySelectorAll('.delete-channel-btn');
    deleteBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            if (confirm('Are you sure you want to stop tracking this channel?')) {
                const id = btn.dataset.id;
                fetch(`/api/channels/${id}`, { method: 'DELETE' })
                    .then(res => res.json())
                    .then(() => {
                        window.location.reload();
                    })
                    .catch(console.error);
            }
        });
    });

    // 6. Export Report Button
    const exportBtns = document.querySelectorAll('.export-btn');
    exportBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const id = btn.dataset.id;
            if (id) {
                const origHTML = btn.innerHTML;
                btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width: 14px; height: 14px; animation: spin 1s linear infinite;"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> Exporting...';
                btn.disabled = true;
                
                fetch(`/api/videos/${id}/export`)
                    .then(res => res.json())
                    .then(data => {
                        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = `insights-report-${id}.json`;
                        document.body.appendChild(a);
                        a.click();
                        document.body.removeChild(a);
                        URL.revokeObjectURL(url);
                        
                        btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width: 14px; height: 14px;"><polyline points="20 6 9 17 4 12"/></svg> Downloaded';
                        setTimeout(() => {
                            btn.innerHTML = origHTML;
                            btn.disabled = false;
                        }, 2000);
                    })
                    .catch(err => {
                        console.error(err);
                        btn.innerHTML = 'Failed';
                        setTimeout(() => {
                            btn.innerHTML = origHTML;
                            btn.disabled = false;
                        }, 2000);
                    });
            }
        });
    });

    // 7. Re-Analyze Button
    const reanalyzeBtns = document.querySelectorAll('.reanalyze-btn');
    reanalyzeBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            if (confirm('This will re-run the full analysis pipeline. Continue?')) {
                const id = btn.dataset.id;
                if (id) {
                    btn.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="width: 14px; height: 14px; animation: spin 1s linear infinite;"><path d="M21 12a9 9 0 1 1-6.219-8.56"/></svg> Starting...';
                    btn.disabled = true;
                    
                    fetch(`/api/videos/${id}/reanalyze`, { method: 'POST' })
                        .then(res => res.json())
                        .then(() => {
                            window.location.reload();
                        })
                        .catch(err => {
                            console.error(err);
                            btn.textContent = 'Failed';
                        });
                }
            }
        });
    });

    // 8. Comment Explorer Search
    const searchInput = document.getElementById('commentSearchInput');
    if (searchInput) {
        let debounceTimer;
        searchInput.addEventListener('input', () => {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                const query = searchInput.value.toLowerCase().trim();
                const items = document.querySelectorAll('.comment-explorer-item');
                let visibleCount = 0;
                items.forEach(item => {
                    const text = item.querySelector('.comment-explorer-text');
                    if (!query || text.textContent.toLowerCase().includes(query)) {
                        item.classList.remove('hidden');
                        visibleCount++;
                    } else {
                        item.classList.add('hidden');
                    }
                });
            }, 200);
        });
    }

    // 9. Animated counters on dashboard stats
    const statValues = document.querySelectorAll('.stat-card-value[data-count]');
    statValues.forEach(el => {
        const target = parseInt(el.dataset.count, 10);
        if (isNaN(target) || target === 0) return;
        
        const duration = 1000;
        const start = performance.now();
        const origText = el.textContent;
        
        function animate(now) {
            const elapsed = now - start;
            const progress = Math.min(elapsed / duration, 1);
            // Ease out cubic
            const eased = 1 - Math.pow(1 - progress, 3);
            const current = Math.round(eased * target);
            el.textContent = current;
            if (progress < 1) {
                requestAnimationFrame(animate);
            } else {
                el.textContent = origText;
            }
        }
        
        // Only animate if element is in viewport
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    requestAnimationFrame(animate);
                    observer.unobserve(el);
                }
            });
        });
        observer.observe(el);
    });
});
