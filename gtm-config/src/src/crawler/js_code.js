(function() {
                    console.log('Enhanced anti-detection script loading...');

                    // Remove bot detection scripts
                    const scripts = document.querySelectorAll('script');
                    scripts.forEach(s => {
                        const content = s.textContent || s.innerHTML || '';
                        if (content.includes('bot') || content.includes('crawler') ||
                            content.includes('spider') || content.includes('scraper') ||
                            content.includes('automation') || content.includes('webdriver') ||
                            content.includes('Access denied') || content.includes('blocked')) {
                            s.remove();
                        }
                    });

                    // Remove access denied messages
                    const elements = document.querySelectorAll('*');
                    elements.forEach(el => {
                        const text = el.textContent || '';
                        if (text.includes('Access to this page has been denied') ||
                            text.includes('Please verify you are human') ||
                            text.includes('Access denied') ||
                            text.includes('Bot detected') ||
                            text.includes('blocked') ||
                            text.includes('Cloudflare')) {
                            el.style.display = 'none';
                            el.remove();
                        }
                    });

                    // Override common bot detection functions
                    window.chrome = { runtime: {} };
                    window.navigator.webdriver = undefined;

                    // Add realistic mouse movements
                    for (let i = 0; i < 3; i++) {
                        setTimeout(() => {
                            const event = new MouseEvent('mousemove', {
                                view: window,
                                bubbles: true,
                                cancelable: true,
                                clientX: Math.random() * window.innerWidth,
                                clientY: Math.random() * window.innerHeight
                            });
                            document.dispatchEvent(event);
                        }, i * 200);
                    }

                    // Simulate human scrolling
                    setTimeout(() => {
                        window.scrollTo(0, Math.random() * 100);
                    }, 500);

                    setTimeout(() => {
                        window.scrollTo(0, Math.random() * 200);
                    }, 1000);

                    // Override window size detection
                    if (window.outerHeight === 0) window.outerHeight = 1040;
                    if (window.outerWidth === 0) window.outerWidth = 1920;

                    // Override common detection methods
                    const originalAddEventListener = EventTarget.prototype.addEventListener;
                    EventTarget.prototype.addEventListener = function(type, listener, options) {
                        if (type === 'mouseenter' || type === 'mouseleave') {
                            // Simulate mouse events
                            setTimeout(() => {
                                if (typeof listener === 'function') {
                                    listener(new MouseEvent(type));
                                }
                            }, Math.random() * 1000);
                        }
                        return originalAddEventListener.call(this, type, listener, options);
                    };

                    console.log('Enhanced anti-detection script loaded successfully');
                })();