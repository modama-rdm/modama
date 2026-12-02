import {screen, waitFor} from '@testing-library/react'
import {beforeEach, describe, expect, it} from 'vitest'
import {installApiMock} from '../api-mock'
import {renderApp, signIn} from '../render'
import {baseWorld} from '../world'
import {FIXTURE_PROJECT} from '../fixtures/project'

/**
 * The old portal had the root of the domain before this app did, so its
 * addresses are still in bookmarks and browser histories. They lead to the page
 * that does the same here, not to the "not found" page.
 */
describe('journey: addresses of the old portal', () => {
    const name = FIXTURE_PROJECT.name
    // A session name with spaces, as the old portal wrote it into an address.
    const session = 'create%20by%20hand'

    beforeEach(() => {
        installApiMock(baseWorld())
    })

    /** Open `from` and wait until the app has settled on an address. */
    const landsOn = async (from: string, to: string) => {
        const {router} = renderApp({route: from})
        await waitFor(() => {
            expect(router.state.navigation.state).toBe('idle')
            expect(router.state.location.pathname + router.state.location.search).toBe(to)
        })
    }

    it('opens Projects for /project/, the old portal\'s page after signing in', async () => {
        signIn(FIXTURE_PROJECT.owner)
        renderApp({route: '/project/'})

        expect(await screen.findByRole('heading', {name: 'Projects'})).toBeInTheDocument()
        expect(screen.queryByText('Unexpected error')).not.toBeInTheDocument()
    })

    it.each([
        ['/project', '/projects'],
        ['/project/add/', '/projects/new'],
        [`/project/${name}/details/`, `/projects/${name}`],
        [`/project/${name}/members/`, `/projects/${name}/members`],
        [`/project/${name}/createdataset/`, `/projects/${name}/sessions/new`],
        [`/project/${name}/seal/${session}/`, `/projects/${name}/sessions/${session}/seal`],
        [`/project/${name}/share/${session}/`, `/projects/${name}/sessions/${session}/ingest`],
    ])('sends %s on to %s', async (from, to) => {
        signIn(FIXTURE_PROJECT.owner)
        await landsOn(from, to)
    })

    it('opens the project itself for the old details address', async () => {
        signIn(FIXTURE_PROJECT.owner)
        renderApp({route: `/project/${name}/details/`})

        expect(await screen.findByRole('heading', {name})).toBeInTheDocument()
    })

    it('asks someone who is not signed in to sign in, and remembers where they were going', async () => {
        await landsOn(`/project/${name}/details/`, `/login?next=${encodeURIComponent(`/projects/${name}`)}`)
        expect(screen.getByLabelText('Username')).toBeInTheDocument()
    })

    it('sends the old portal\'s logout link to the sign-in page', async () => {
        await landsOn('/logout', '/login')
    })

    it('and on to Projects for someone who is signed in here', async () => {
        signIn(FIXTURE_PROJECT.owner)
        await landsOn('/logout', '/projects')
    })

    it('still shows "not found" for an address neither portal had', async () => {
        signIn(FIXTURE_PROJECT.owner)
        renderApp({route: '/project/unknown/page/of/nothing'})

        expect(await screen.findByText('Unexpected error')).toBeInTheDocument()
    })
})
