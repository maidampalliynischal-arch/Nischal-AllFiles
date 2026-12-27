#include <stdio.h>

/* void main() {
    int year, period;
    float amount, inrate, value;

    printf("Input amount, interest rate, and period\n\n");
    scanf("%f %f %d", &amount, &inrate, &period);
    printf("\n");
    year = 1;

    while (year <= period) {
        value = amount * (1 + inrate / 100);
        printf("Year %d: %8.2f\n", year, value);
        amount = value;
        year++;
    }
}*/



/*{
    int amount;
    float totalamount, gst;

      printf("Enter the amount: ");
      scanf("%d", &amount);
      gst = amount * 0.18;
      totalamount = amount + gst;
      printf("Total amount: %.2f", totalamount);




}*/



/*{
  int p, t;
  float r, ta;
  
  printf("Principle amount: ");
  scanf("%d", &p);

  printf("Rate: ");
  scanf("%f", &r);
  
  printf("time: ");
  scanf("%d", &t);
  
  ta = p + ((p * r * t)/100);
  printf("Total amount to pay : %.2f", ta);

}*/

/*void main()
{
    int i;

    for(i=0; i<10; i+=2)
    {
         printf("%d\n", i);
    }

    
}*/

/*void main()
{
    int sum = 0;
    int i;
    for(i = 0; i<5; i++ )
    {
        sum = sum +i;   
    }
  printf("%d", sum);
}*/

/*void main()
{
    int i;
    for (i=5; i>0; i--)
    {
        printf("%d\n",i);
    } 
}*/


void main()
{
    int i,j;
    for (i=1;i<=10; i++)
    {
        for(j=1;j<=10;j++)
        {
             printf("%d ", i*j);
        }
    printf("\n");
    }
}