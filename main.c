#include <stdio.h>
int main(void)
{
    int x = 4;
    char c ='a';
    while (x>=1)
    {
        int y = x;
        while(y > 0)
        {
            printf(" %c",c);
            y-=1;
        }
        printf("\n");
        x-=1;
    }
}
       
